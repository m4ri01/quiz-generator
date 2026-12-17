import json
from hashlib import sha256

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from quizzes.models import Quiz

from .models import Attempt, AttemptQuestion


@transaction.atomic
def start_attempt(quiz_id, user):
    quiz = Quiz.objects.select_for_update().get(pk=quiz_id, material__owner=user)
    responses = AttemptQuestion.objects.filter(attempt=OuterRef("pk"))
    current = quiz.attempts.filter(Exists(responses), submitted_at__isnull=True).order_by("-pk").first()
    if current is not None:
        return current

    snapshots = []
    for question in quiz.questions.prefetch_related("choices"):
        choices = list(question.choices.all())
        correct = [index for index, choice in enumerate(choices, start=1) if choice.is_correct]
        if len(choices) < 2 or len(correct) != 1:
            raise ValidationError("Paket ini memiliki soal yang belum lengkap.")
        options = [choice.text for choice in choices]
        key = sha256(json.dumps([question.text, options, correct[0]], ensure_ascii=False).encode()).hexdigest()
        snapshots.append(AttemptQuestion(
            position=question.position, text=question.text, options=options,
            correct_index=correct[0], explanation_key=key,
        ))

    if not snapshots:
        raise ValidationError("Paket ini belum punya soal.")
    attempt = quiz.attempts.create(total_questions=len(snapshots))
    for question in snapshots:
        question.attempt = attempt
    AttemptQuestion.objects.bulk_create(snapshots)
    return attempt


@transaction.atomic
def submit_attempt(attempt, answers):
    locked = Attempt.objects.select_for_update().get(pk=attempt.pk)
    if locked.submitted_at is not None:
        return locked

    questions = list(locked.responses.all())
    for question in questions:
        question.selected_index = answers[f"answer_{question.pk}"]
    AttemptQuestion.objects.bulk_update(questions, ["selected_index"])
    locked.answered_count = sum(question.selected_index is not None for question in questions)
    locked.correct_count = sum(question.selected_index == question.correct_index for question in questions)
    locked.submitted_at = timezone.now()
    locked.save(update_fields=["answered_count", "correct_count", "submitted_at"])
    return locked
