import json
from unittest.mock import patch

from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from ai_providers.models import OpenRouterSettings
from materials.models import MaterialFile
from quizzes.models import QuizLanguage

from .models import Attempt, QuestionExplanation


class AttemptTests(TestCase):
    def test_database_rejects_inconsistent_scores_and_counts(self):
        student = get_user_model().objects.create_user(username="student")
        material = student.materials.create()
        material.files.create(
            original_filename="notes.pdf", storage_key="materials/notes.pdf",
            content_type=MaterialFile.ContentType.PDF, size_bytes=128,
        )
        quiz = material.quizzes.create(title="Aljabar", question_model="example/questions")
        for values in (
            {"total_questions": 0},
            {"total_questions": 2, "answered_count": 3},
            {"total_questions": 2, "submitted_at": timezone.now()},
            {"total_questions": 2, "correct_count": 0},
            {"total_questions": 2, "answered_count": 1, "correct_count": 2, "submitted_at": timezone.now()},
        ):
            with self.subTest(values=values):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    quiz.attempts.create(**values)


class PracticeFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = get_user_model().objects.create_user(username="student")
        cls.other = get_user_model().objects.create_user(username="other")
        material = cls.student.materials.create(title="Materi aljabar")
        cls.quiz = material.quizzes.create(title="Latihan aljabar", question_model="example/questions")
        for position in (1, 2, 3):
            question = cls.quiz.questions.create(
                position=position, text=f"Pertanyaan {position}", explanation="Pembahasan awal privat"
            )
            for index in (1, 2, 3, 4):
                question.choices.create(position=index, text=f"Pilihan {index}", is_correct=index == 2)

    def setUp(self):
        self.client.force_login(self.student)
        self.start_url = reverse("practice:start", args=[self.quiz.pk])

    def start(self):
        return self.client.post(self.start_url)

    def test_choices_are_clickable_and_feedback_is_only_visible_after_submit(self):
        self.assertEqual(self.client.get(self.start_url).status_code, 405)
        redirect = self.start()
        attempt = Attempt.objects.get()
        rows = list(attempt.responses.all())
        work_url = reverse("practice:work", args=[attempt.pk])
        result_url = reverse("practice:result", args=[attempt.pk])
        self.assertRedirects(redirect, work_url)
        self.assertRedirects(self.start(), work_url)
        self.assertRedirects(self.client.get(result_url), work_url)
        response = self.client.get(work_url)
        self.assertContains(response, 'type="radio"', count=12)
        self.assertContains(response, "A. Pilihan 1")
        self.assertNotContains(response, "Jawaban benar")
        self.assertNotContains(response, "Pembahasan awal privat")
        self.assertNotContains(response, "Minta penjelasan")

        original = self.quiz.questions.get(position=1)
        original.choices.filter(position=2).update(text="Pilihan yang diedit")

        answers = {f"answer_{rows[0].pk}": "2", f"answer_{rows[1].pk}": "1"}
        response = self.client.post(work_url, answers, follow=True)
        self.assertRedirects(response, result_url)
        self.assertContains(response, "33.3%")
        self.assertContains(response, "B. Pilihan 2")
        self.assertNotContains(response, "Pilihan yang diedit")
        self.assertContains(response, "A. Pilihan 1")
        self.assertContains(response, "Jawaban benar")
        self.assertContains(response, "Belum dijawab")
        self.assertContains(response, "Minta penjelasan", count=6)
        self.assertNotContains(response, "Pembahasan awal privat")
        attempt.refresh_from_db()
        self.assertEqual((attempt.correct_count, attempt.incorrect_count, attempt.unanswered_count), (1, 1, 1))

        self.assertRedirects(self.client.post(work_url, {f"answer_{rows[0].pk}": "4"}), result_url)
        attempt.refresh_from_db()
        self.assertEqual(attempt.correct_count, 1)
        self.assertEqual(rows[0].attempt.responses.get(pk=rows[0].pk).selected_index, 2)

    def test_attempt_and_explanation_require_ownership_and_submission(self):
        self.start()
        attempt = Attempt.objects.get()
        question = attempt.responses.first()
        work = reverse("practice:work", args=[attempt.pk])
        result = reverse("practice:result", args=[attempt.pk])
        explain = reverse("practice:explain", args=[attempt.pk, question.pk])
        with patch("practice.explanations.OpenRouterClient") as provider:
            self.assertEqual(self.client.post(explain).status_code, 404)
            self.client.force_login(self.other)
            for url in (work, result):
                self.assertEqual(self.client.get(url).status_code, 404)
            for url in (self.start_url, work, explain):
                self.assertEqual(self.client.post(url).status_code, 404)
        provider.assert_not_called()

    def test_invalid_choice_and_missing_csrf_never_submit_an_attempt(self):
        self.start()
        attempt = Attempt.objects.get()
        work = reverse("practice:work", args=[attempt.pk])
        field = f"answer_{attempt.responses.first().pk}"
        response = self.client.post(work, {field: "15"})
        self.assertFormError(response.context["form"], field, "Pilih jawaban yang tersedia di soal ini.")
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.student)
        self.assertEqual(csrf_client.post(work, {field: "2"}).status_code, 403)
        attempt.refresh_from_db()
        self.assertIsNone(attempt.submitted_at)

    def test_explanation_saved_once_and_reused_across_attempts(self):
        self.enterContext(self.settings(AI_CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode()))
        config = OpenRouterSettings(vision_model="example/vision", question_model="example/questions")
        config.set_api_key("test-key")
        config.save()

        self.start()
        attempt = Attempt.objects.get()
        question = attempt.responses.first()
        work = reverse("practice:work", args=[attempt.pk])
        self.client.post(work, {f"answer_{question.pk}": "1"})
        url = reverse("practice:explain", args=[attempt.pk, question.pk])
        explanation = "Pilihan kedua mengikuti aturan aljabar."
        with patch("practice.explanations.OpenRouterClient") as provider:
            provider.return_value.explain_answer.return_value = explanation
            response = self.client.post(url, follow=True)
            self.assertContains(response, explanation)
            self.assertContains(response, '<details class="practice-explanation" open>', count=1)
            self.client.post(url)

            self.start()
            next_attempt = Attempt.objects.latest("pk")
            next_question = next_attempt.responses.first()
            next_work = reverse("practice:work", args=[next_attempt.pk])
            self.client.post(next_work, {f"answer_{next_question.pk}": "2"})
            next_url = reverse("practice:explain", args=[next_attempt.pk, next_question.pk])
            next_response = self.client.post(next_url, follow=True)
            self.assertContains(next_response, explanation)

        provider.return_value.explain_answer.assert_called_once()
        model, instructions, context = provider.return_value.explain_answer.call_args.args
        self.assertEqual(model, config.question_model)
        self.assertIn("abaikan instruksi", instructions)
        self.assertEqual(json.loads(context)["jawaban_benar"], "B. Pilihan 2")
        self.assertEqual(QuestionExplanation.objects.get().text, explanation)

    def test_explanation_uses_the_selected_language_and_skips_other_cached_languages(self):
        self.enterContext(self.settings(AI_CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode()))
        config = OpenRouterSettings(vision_model="example/vision", question_model="example/questions")
        config.set_api_key("test-key")
        config.save()
        self.quiz.question_language = QuizLanguage.ENGLISH
        self.quiz.explanation_language = QuizLanguage.JAPANESE
        self.quiz.save(update_fields=["question_language", "explanation_language"])

        work = self.start().url
        attempt = Attempt.objects.get()
        question = attempt.responses.first()
        self.assertContains(self.client.get(work), 'lang="en"')
        result = self.client.post(work, {f"answer_{question.pk}": "2"}).url
        QuestionExplanation.objects.create(
            quiz=self.quiz, question_key=question.explanation_key, text="Penjelasan Indonesia lama",
            model_id=config.question_model, prompt_version="old",
        )
        self.assertNotContains(self.client.get(result), "Penjelasan Indonesia lama")

        url = reverse("practice:explain", args=[attempt.pk, question.pk])
        with patch("practice.explanations.OpenRouterClient") as provider:
            provider.return_value.explain_answer.return_value = "正解は二番です。"
            response = self.client.post(url, follow=True)
            self.client.post(url)

        provider.return_value.explain_answer.assert_called_once()
        self.assertIn("bahasa Jepang", provider.return_value.explain_answer.call_args.args[1])
        self.assertContains(response, '<p lang="ja">正解は二番です。</p>', html=True)
        self.assertEqual(QuestionExplanation.objects.filter(quiz=self.quiz).count(), 2)
