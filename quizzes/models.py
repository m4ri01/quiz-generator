from django.db import models


class QuizLanguage(models.TextChoices):
    INDONESIAN = "id", "Indonesia"
    ENGLISH = "en", "Inggris"
    JAPANESE = "ja", "Jepang"


class Quiz(models.Model):
    class PromptStyle(models.TextChoices):
        THEORY = "theory", "Teori"
        STORY = "story", "Soal cerita"
        CASE = "case_study", "Studi kasus"

    material = models.ForeignKey(
        "materials.Material",
        on_delete=models.PROTECT,
        related_name="quizzes",
        db_index=False,
    )
    title = models.CharField(max_length=200)
    vision_model = models.CharField(max_length=200, blank=True)
    question_model = models.CharField(max_length=200)
    question_language = models.CharField(max_length=2, choices=QuizLanguage.choices, default=QuizLanguage.INDONESIAN)
    explanation_language = models.CharField(max_length=2, choices=QuizLanguage.choices, default=QuizLanguage.INDONESIAN)
    prompt_style = models.CharField(max_length=16, choices=PromptStyle.choices, blank=True)
    prompt_version = models.CharField(max_length=24, blank=True)
    generation_token = models.UUIDField(null=True, blank=True, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["material", "-created_at"], name="quiz_material_recent")
        ]
        constraints = [
            models.CheckConstraint(condition=~models.Q(title=""), name="quiz_title_present"),
            models.CheckConstraint(
                condition=~models.Q(question_model=""), name="quiz_question_model_present"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    question_language__in=QuizLanguage.values,
                    explanation_language__in=QuizLanguage.values,
                ),
                name="quiz_languages_supported",
            ),
        ]


class AdditionalQuizSource(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="additional_sources")
    material = models.ForeignKey(
        "materials.Material", on_delete=models.PROTECT, related_name="additional_quiz_sources"
    )

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["quiz", "material"], name="quiz_additional_source_unique"),
        ]


class Question(models.Model):
    quiz = models.ForeignKey(
        Quiz, on_delete=models.CASCADE, related_name="questions", db_index=False
    )
    position = models.PositiveIntegerField()
    text = models.TextField()
    explanation = models.TextField(blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["quiz", "position"], name="question_quiz_position"),
            models.CheckConstraint(
                condition=models.Q(position__gt=0) & ~models.Q(text=""),
                name="question_position_and_text_valid",
            ),
        ]


class AnswerChoice(models.Model):
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="choices", db_index=False
    )
    position = models.PositiveIntegerField()
    text = models.TextField()
    is_correct = models.BooleanField(default=False)

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["question", "position"], name="choice_question_position"
            ),
            models.UniqueConstraint(
                fields=["question"],
                condition=models.Q(is_correct=True),
                name="choice_one_correct",
            ),
            models.CheckConstraint(
                condition=models.Q(position__gt=0) & ~models.Q(text=""),
                name="choice_position_and_text_valid",
            ),
        ]
