import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import MaterialEditForm, MaterialUploadForm
from .models import Material
from .services import delete_material, save_material
from .storage import MATERIAL_STORAGE_ERRORS


logger = logging.getLogger(__name__)


def _save_form(form, user):
    material = form.save(commit=False)
    if material.pk is None:
        material.owner = user
    remove_ids = [attachment.pk for attachment in form.cleaned_data.get("remove_files", ())]
    try:
        save_material(material, form.cleaned_data["file"], remove_ids)
    except Material.DoesNotExist:
        raise Http404 from None
    except ValidationError as error:
        form.add_error(None, error)
    except (*MATERIAL_STORAGE_ERRORS, DatabaseError) as error:
        logger.error("Material save failed for user %s (%s)", user.pk, type(error).__name__)
        form.add_error("file", "File belum tersimpan. Coba unggah lagi.")
    else:
        return True
    return False


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def upload_material(request):
    is_post = request.method == "POST"
    form = MaterialUploadForm(request.POST, request.FILES) if is_post else MaterialUploadForm()
    if is_post and form.is_valid() and _save_form(form, request.user):
        messages.success(request, "Materi berhasil diunggah.")
        return redirect("materials:upload")

    materials = request.user.materials.prefetch_related("files").order_by("-created_at", "-pk")
    return render(
        request,
        "materials/upload.html",
        {
            "form": form,
            "material_page": Paginator(materials, 10).get_page(request.GET.get("page")),
        },
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def edit_material(request, pk):
    material = get_object_or_404(request.user.materials.prefetch_related("files"), pk=pk)
    is_post = request.method == "POST"
    form = MaterialEditForm(
        request.POST if is_post else None,
        request.FILES if is_post else None,
        instance=material,
    )
    if is_post and form.is_valid() and _save_form(form, request.user):
        messages.success(request, "Perubahan materi tersimpan.")
        return redirect("materials:upload")

    return render(
        request,
        "materials/edit.html",
        {"form": form, "material": material, "has_quizzes": material.is_used_by_quizzes()},
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def confirm_delete_material(request, pk):
    material = get_object_or_404(request.user.materials, pk=pk)
    has_quizzes = material.is_used_by_quizzes()
    if request.method == "POST" and not has_quizzes:
        try:
            delete_material(material)
        except Material.DoesNotExist:
            raise Http404 from None
        except ProtectedError:
            has_quizzes = True
        else:
            messages.success(request, "Materi dihapus.")
            return redirect("materials:upload")

    return render(
        request,
        "materials/confirm_delete.html",
        {"material": material, "has_quizzes": has_quizzes},
        status=409 if request.method == "POST" else 200,
    )
