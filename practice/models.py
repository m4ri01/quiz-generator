from string import ascii_uppercase

from django.db import models

from quizzes.models import QuizLanguage


class Attempt(models.Model):
    quiz = models.ForeignKey(
        "quizzes.Quiz", on_delete=models.PROTECT, related_name="attempts", db_index=False
    )
    total_questions = models.PositiveIntegerField()
    answered_count = models.PositiveIntegerField(default=0)
    correct_count = models.PositiveIntegerField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def score_percent(self):
        if self.submitted_at is not None:
            return 100 * self.correct_count / self.total_questions

    @property
    def incorrect_count(self):
        return self.answered_count - self.correct_count

    @property
    def unanswered_count(self):
        return self.total_questions - self.answered_count

    class Meta:
        indexes = [models.Index(fields=["quiz", "-created_at", "-id"], name="attempt_quiz_recent")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    total_questions__gt=0, answered_count__lte=models.F("total_questions")
                ),
                name="attempt_answer_count_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(submitted_at__isnull=True, correct_count__isnull=True)
                    | models.Q(
                        submitted_at__isnull=False,
                        correct_count__isnull=False,
                        correct_count__lte=models.F("answered_count"),
                    )
                ),
                name="attempt_score_matches_submission",
            ),
        ]


class AttemptQuestion(models.Model):
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name="responses", db_index=False)
    position = models.PositiveIntegerField()
    text = models.TextField()
    options = models.JSONField()
    correct_index = models.PositiveSmallIntegerField()
    selected_index = models.PositiveSmallIntegerField(null=True, blank=True)
    explanation_key = models.CharField(max_length=64)

    @property
    def choices(self):
        return [(index, self._option_label(index)) for index in range(1, len(self.options) + 1)]

    @property
    def selected_answer(self):
        return self._option_label(self.selected_index) if self.selected_index is not None else ""

    @property
    def correct_answer(self):
        return self._option_label(self.correct_index)

    @property
    def result(self):
        if self.selected_index is None:
            return "unanswered"
        return "correct" if self.selected_index == self.correct_index else "incorrect"

    def _option_label(self, index):
        label = ascii_uppercase[index - 1] if index <= len(ascii_uppercase) else str(index)
        return f"{label}. {self.options[index - 1]}"

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["attempt", "position"], name="attempt_question_position"),
            models.CheckConstraint(
                condition=models.Q(position__gt=0, correct_index__gt=0)
                & (models.Q(selected_index__isnull=True) | models.Q(selected_index__gt=0)),
                name="attempt_question_indexes_valid",
            ),
        ]


class QuestionExplanation(models.Model):
    quiz = models.ForeignKey(
        "quizzes.Quiz", on_delete=models.CASCADE, related_name="cached_explanations", db_index=False
    )
    question_key = models.CharField(max_length=64)
    language = models.CharField(max_length=2, choices=QuizLanguage.choices, default=QuizLanguage.INDONESIAN)
    text = models.TextField()
    model_id = models.CharField(max_length=200)
    prompt_version = models.CharField(max_length=24)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["quiz", "question_key", "language"], name="practice_cached_explanation_language"),
            models.CheckConstraint(condition=models.Q(language__in=QuizLanguage.values), name="practice_explanation_language_supported"),
        ]
