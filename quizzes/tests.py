import json
from unittest.mock import patch
from uuid import uuid4

from cryptography.fernet import Fernet
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from haystack.dataclasses import ChatMessage
from openai import LengthFinishReasonError
from openai.types.chat import ChatCompletion

from ai_providers.models import OpenRouterSettings
from materials.models import MaterialFile

from .models import AnswerChoice, Question, Quiz, QuizLanguage


class QuizSchemaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        owner = get_user_model().objects.create_user(username="student")
        cls.material = owner.materials.create()
        cls.material.files.create(
            original_filename="notes.png",
            storage_key="materials/notes.png",
            content_type=MaterialFile.ContentType.PNG,
            size_bytes=100,
        )
        cls.quiz = cls.material.quizzes.create(
            title="Arithmetic",
            vision_model="provider/vision",
            question_model="provider/questions",
        )

    def test_quiz_keeps_its_source_and_stores_questions_in_order(self):
        self.material.quizzes.create(title="More arithmetic", question_model="provider/questions")
        second = self.quiz.questions.create(position=2, text="What is 2 + 2?")
        first = self.quiz.questions.create(position=1, text="What is 1 + 1?", explanation="1 + 1 = 2.")
        correct = first.choices.create(position=2, text="2", is_correct=True)
        incorrect = first.choices.create(position=1, text="1")

        self.assertEqual(list(self.quiz.questions.all()), [first, second])
        self.assertEqual(list(first.choices.all()), [incorrect, correct])
        self.assertEqual(first.choices.get(is_correct=True), correct)
        self.assertEqual(first.explanation, "1 + 1 = 2.")
        with self.assertRaises(ProtectedError):
            self.material.delete()

        self.quiz.delete()
        self.assertFalse(Question.objects.exists())
        self.assertFalse(AnswerChoice.objects.exists())
        self.assertTrue(Quiz.objects.filter(material=self.material).exists())

    def test_database_prevents_duplicate_positions_and_two_correct_choices(self):
        question = self.quiz.questions.create(position=1, text="What is 1 + 1?")
        question.choices.create(position=1, text="2", is_correct=True)

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.quiz.questions.create(position=1, text="Different question")
        with self.assertRaises(IntegrityError), transaction.atomic():
            question.choices.create(position=1, text="3")
        with self.assertRaises(IntegrityError), transaction.atomic():
            question.choices.create(position=2, text="3", is_correct=True)


class QuizGeneratorTests(TestCase):
    def setUp(self):
        self.enterContext(self.settings(
            STORAGES={**settings.STORAGES, "private_materials": {"BACKEND": "django.core.files.storage.InMemoryStorage"}},
            AI_CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode(),
        ))
        self.student = get_user_model().objects.create_user(username="student")
        self.other = get_user_model().objects.create_user(username="other")
        self.client.force_login(self.student)
        self.url = reverse("quizzes:generate")
        self.pdf = self.make_material(self.student, "Ringkasan", "catatan.pdf", "application/pdf")
        self.image = self.make_material(self.student, "Diagram", "diagram.png", "image/png")
        self.data = {
            "title": "Paket aljabar", "materials": [self.pdf.pk, self.image.pk],
            "prompt_style": Quiz.PromptStyle.CASE, "count": 1, "token": str(uuid4()),
        }
        config = OpenRouterSettings(vision_model="example/vision", question_model="example/questions")
        config.set_api_key("test-key")
        config.save()

    def make_material(self, owner, title, filename, content_type):
        material = owner.materials.create(title=title)
        storage_key = storages["private_materials"].save(filename, ContentFile(b"test material bytes"))
        material.files.create(
            original_filename=filename, storage_key=storage_key, content_type=content_type, size_bytes=19,
        )
        return material

    @staticmethod
    def reply(questions=None):
        if questions is None:
            questions = [{
                "text": "Berapa hasilnya?", "choices": {"A": "1", "B": "2", "C": "3", "D": "4"},
                "correct": "B", "explanation": "Pembahasan privat.",
            }]
        return {"replies": [ChatMessage.from_assistant(json.dumps({"questions": questions}))]}

    def test_form_shows_owned_materials_and_all_prompt_styles(self):
        self.make_material(self.other, "Materi privat", "other.pdf", "application/pdf")
        response = self.client.get(self.url)
        for text in ("Ringkasan", "Diagram", "Teori", "Soal cerita", "Studi kasus"):
            self.assertContains(response, text)
        self.assertNotContains(response, "Materi privat")

    def test_uses_haystack_for_pdf_and_image_and_saves_owned_quiz_once(self):
        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            chat = generator.return_value.run
            chat.side_effect = [
                {"replies": [ChatMessage.from_assistant("Ringkasan aljabar")]}, self.reply(),
            ]
            response = self.client.post(self.url, self.data)
            retry = self.client.post(self.url, self.data)

        quiz = Quiz.objects.get()
        self.assertRedirects(response, reverse("quizzes:detail", args=[quiz.pk]))
        self.assertEqual(response.url, retry.url)
        self.assertEqual(chat.call_count, 2)
        self.assertEqual(quiz.material, self.pdf)
        self.assertEqual(quiz.additional_sources.get().material, self.image)
        self.assertEqual(quiz.prompt_style, Quiz.PromptStyle.CASE)
        self.assertEqual(quiz.question_language, QuizLanguage.INDONESIAN)
        self.assertEqual(quiz.explanation_language, QuizLanguage.INDONESIAN)
        self.assertTrue(quiz.prompt_version)
        with self.assertRaises(ProtectedError):
            self.image.delete()

        extraction = chat.call_args_list[0].args[0][-1]
        self.assertEqual(len(extraction.files), 1)
        self.assertEqual(len(extraction.images), 1)
        completion = chat.call_args_list[1]
        self.assertIn("skenario", completion.args[0][0].text)
        self.assertEqual(completion.args[0][1].text, "Ringkasan aljabar")
        self.assertEqual(completion.kwargs["generation_kwargs"]["response_format"]["type"], "json_schema")

        question = quiz.questions.get()
        self.assertEqual(list(question.choices.values_list("text", flat=True)), ["1", "2", "3", "4"])
        self.assertEqual(question.choices.get(is_correct=True).text, "2")
        detail = self.client.get(response.url)
        self.assertContains(detail, "Mulai latihan")
        self.assertContains(detail, "Diagram")
        self.assertNotContains(detail, "Pembahasan privat.")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(response.url).status_code, 404)

    def test_uses_independently_selected_question_and_explanation_languages(self):
        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            chat = generator.return_value.run
            chat.side_effect = [
                {"replies": [ChatMessage.from_assistant("Ringkasan aljabar")]},
                self.reply([{
                    "text": "答えは何ですか？",
                    "choices": {"A": "一", "B": "二", "C": "三", "D": "四"},
                    "correct": "B", "explanation": "The correct answer is two.",
                }]),
            ]
            response = self.client.post(self.url, {
                **self.data, "question_language": QuizLanguage.JAPANESE,
                "explanation_language": QuizLanguage.ENGLISH,
            })

        quiz = Quiz.objects.get()
        self.assertRedirects(response, reverse("quizzes:detail", args=[quiz.pk]))
        self.assertEqual(quiz.question_language, QuizLanguage.JAPANESE)
        self.assertEqual(quiz.explanation_language, QuizLanguage.ENGLISH)
        prompt = chat.call_args_list[1].args[0][0].text
        self.assertIn("seluruh pilihan jawaban dalam bahasa Jepang", prompt)
        self.assertIn("pembahasan dalam bahasa Inggris", prompt)
        self.assertEqual(quiz.questions.get().choices.get(is_correct=True).text, "二")

    def test_rejects_unsupported_languages_without_calling_the_provider(self):
        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            response = self.client.post(self.url, {
                **self.data, "question_language": "xx", "explanation_language": "xx",
            })
        self.assertEqual(set(response.context["form"].errors), {"question_language", "explanation_language"})
        generator.assert_not_called()

    def test_rejects_another_users_material_before_calling_provider(self):
        private = self.make_material(self.other, "Materi privat", "other.pdf", "application/pdf")
        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            response = self.client.post(self.url, {**self.data, "materials": [self.pdf.pk, private.pk]})
        self.assertFormError(response.context["form"], "materials", "Pilih materi yang ada di daftar Anda.")
        generator.assert_not_called()
        self.assertFalse(Quiz.objects.exists())

    def test_discards_invalid_output_without_saving_partial_quiz(self):
        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            generator.return_value.run.side_effect = [
                {"replies": [ChatMessage.from_assistant("Ringkasan aljabar")]}, self.reply([]),
            ]
            response = self.client.post(self.url, self.data)
        self.assertContains(response, "AI tidak mengembalikan soal yang lengkap dan valid")
        self.assertFalse(Quiz.objects.exists())
        self.assertFalse(Question.objects.exists())

    def test_retries_each_truncated_stage_once_with_more_completion_tokens(self):
        truncated = {"replies": [ChatMessage.from_assistant(meta={"finish_reason": "length"})]}
        sdk_error = LengthFinishReasonError(completion=ChatCompletion(
            id="test", choices=[], created=0, model="example/questions", object="chat.completion",
        ))
        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            chat = generator.return_value.run
            chat.side_effect = [
                truncated,
                {"replies": [ChatMessage.from_assistant("Ringkasan lengkap")]},
                sdk_error,
                self.reply(),
            ]
            response = self.client.post(self.url, self.data)

        self.assertRedirects(response, reverse("quizzes:detail", args=[Quiz.objects.get().pk]))
        options = [call.kwargs["generation_kwargs"] for call in chat.call_args_list]
        self.assertEqual(len(options), 4)
        self.assertLess(options[0]["max_completion_tokens"], options[1]["max_completion_tokens"])
        self.assertLess(options[2]["max_completion_tokens"], options[3]["max_completion_tokens"])
        self.assertTrue(all("max_tokens" not in item for item in options))
        self.assertEqual(options[2]["response_format"], options[3]["response_format"])

    def test_reports_stage_when_retry_still_truncated(self):
        truncated = {"replies": [ChatMessage.from_assistant("Parsial", meta={"finish_reason": "length"})]}
        for prefix, error in (
            ([], "Ringkasan AI terpotong. Pilih lebih sedikit materi"),
            ([{"replies": [ChatMessage.from_assistant("Ringkasan lengkap")]}], "Soal dari AI masih terpotong. Kurangi jumlah soal"),
        ):
            with self.subTest(error=error):
                with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
                    chat = generator.return_value.run
                    chat.side_effect = [*prefix, truncated, truncated]
                    with self.assertLogs("quizzes.generation", "WARNING"):
                        response = self.client.post(self.url, self.data)
                self.assertContains(response, error)
                self.assertEqual(chat.call_count, len(prefix) + 2)
                self.assertFalse(Quiz.objects.exists())

    def test_rejects_material_changed_during_generation(self):
        def chat(messages, **kwargs):
            if "response_format" not in kwargs["generation_kwargs"]:
                return {"replies": [ChatMessage.from_assistant("Ringkasan aljabar")]}
            self.pdf.updated_at = timezone.now()
            self.pdf.save(update_fields=["updated_at"])
            return self.reply()

        with patch("ai_providers.openrouter.OpenAIChatGenerator") as generator:
            generator.return_value.run.side_effect = chat
            response = self.client.post(self.url, self.data)
        self.assertContains(response, "Materi berubah ketika soal dibuat")
        self.assertFalse(Quiz.objects.exists())
