from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .forms import ProviderSettingsForm
from .models import OpenRouterSettings
from .permissions import can_manage_provider


@sensitive_post_parameters("api_key")
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def provider_settings(request):
    if not can_manage_provider(request.user):
        raise PermissionDenied

    queryset = OpenRouterSettings.objects.all()
    if request.method == "POST":
        queryset = queryset.select_for_update()
    configuration = queryset.first()
    form = ProviderSettingsForm(
        request.POST if request.method == "POST" else None, instance=configuration
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            if configuration is not None or not OpenRouterSettings.objects.exists():
                raise
            form.add_error(None, "Pengaturan baru saja dibuat. Muat ulang halaman untuk mengedit.")
        else:
            messages.success(request, "Pengaturan OpenRouter tersimpan.")
            return redirect("ai_providers:settings")

    return render(
        request,
        "ai_providers/settings.html",
        {"form": form, "is_configured": configuration is not None},
    )
