from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from materials.models import Material

from .models import AnswerChoice, Question, Quiz


class QuizSchemaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        owner = get_user_model().objects.create_user(username="student")
        cls.material = Material.objects.create(
            owner=owner,
            original_filename="notes.png",
            storage_key="materials/notes.png",
            content_type=Material.ContentType.PNG,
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
