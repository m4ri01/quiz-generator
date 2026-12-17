from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe, require_http_methods

from .forms import GenerateQuizForm
from .generation import QuizGenerationError, generate_quiz
from .models import Quiz
from .prompts import STYLES


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def generate(request):
    form = GenerateQuizForm(request.user, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            quiz = generate_quiz(request.user, **form.cleaned_data)
        except QuizGenerationError as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Paket soal berhasil dibuat.")
            return redirect("quizzes:detail", pk=quiz.pk)

    style_options = [(option, STYLES[option.data["value"]][0]) for option in form["prompt_style"]]
    return render(
        request, "quizzes/generate.html",
        {"form": form, "style_options": style_options, "has_materials": request.user.materials.exists()},
    )


@never_cache
@login_required
@require_safe
def detail(request, pk):
    quizzes = Quiz.objects.filter(material__owner=request.user).select_related("material").prefetch_related(
        "material__files", "additional_sources__material__files",
    )
    quiz = get_object_or_404(quizzes, pk=pk)
    latest_result = quiz.attempts.filter(submitted_at__isnull=False, responses__isnull=False).order_by("-submitted_at", "-pk").first()
    return render(request, "quizzes/detail.html", {
        "quiz": quiz, "question_count": quiz.questions.count(), "latest_result": latest_result,
    })
