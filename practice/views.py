from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Exists, OuterRef
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from quizzes.models import Quiz

from .explanations import get_explanation
from .forms import SubmitAnswersForm
from .models import Attempt, AttemptQuestion
from .services import start_attempt, submit_attempt


def _owned_attempt(user, pk):
    responses = AttemptQuestion.objects.filter(attempt=OuterRef("pk"))
    return get_object_or_404(
        Attempt.objects.filter(Exists(responses), quiz__material__owner=user).select_related("quiz"),
        pk=pk,
    )


@never_cache
@login_required
@require_POST
def start(request, quiz_id):
    try:
        attempt = start_attempt(quiz_id, request.user)
    except Quiz.DoesNotExist:
        raise Http404 from None
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect("quizzes:detail", pk=quiz_id)
    return redirect("practice:work", pk=attempt.pk)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def work(request, pk):
    attempt = _owned_attempt(request.user, pk)
    if attempt.submitted_at is not None:
        return redirect("practice:result", pk=pk)

    questions = list(attempt.responses.defer("correct_index", "explanation_key"))
    form = SubmitAnswersForm(questions, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        submit_attempt(attempt, form.cleaned_data)
        return redirect("practice:result", pk=pk)

    return render(request, "practice/work.html", {"attempt": attempt, "form": form})


@never_cache
@login_required
@require_safe
def result(request, pk):
    attempt = _owned_attempt(request.user, pk)
    if attempt.submitted_at is None:
        return redirect("practice:work", pk=pk)

    questions = list(attempt.responses.all())
    saved = dict(attempt.quiz.cached_explanations.filter(
        language=attempt.quiz.explanation_language,
        question_key__in=[question.explanation_key for question in questions]
    ).values_list("question_key", "text"))
    rows = [(question, saved.get(question.explanation_key)) for question in questions]
    return render(
        request, "practice/result.html",
        {"attempt": attempt, "rows": rows, "open_explanation": request.GET.get("explanation")},
    )


@never_cache
@login_required
@require_POST
def explain(request, pk, question_id):
    attempt = _owned_attempt(request.user, pk)
    if attempt.submitted_at is None:
        raise Http404
    question = get_object_or_404(attempt.responses.select_related("attempt__quiz"), pk=question_id)
    try:
        get_explanation(question)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect("practice:result", pk=pk)
    url = reverse("practice:result", kwargs={"pk": pk})
    return redirect(f"{url}?explanation={question_id}#question-{question_id}")
