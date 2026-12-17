from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.core.management.base import CommandError
from django.templatetags.static import static
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from materials.models import MaterialFile


class CreateUserCommandTests(TestCase):
    password = "A safe test password 93!"

    def test_creates_regular_account_that_can_log_in(self):
        output = StringIO()
        with patch("accounts.management.commands.createuser.getpass", side_effect=[self.password] * 2):
            call_command("createuser", "student", stdout=output)

        user = get_user_model().objects.get(username="student")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertNotIn(self.password, output.getvalue())
        self.assertTrue(self.client.login(username="student", password=self.password))

    def test_rejects_invalid_credentials_and_preserves_existing_account(self):
        existing = get_user_model().objects.create_user(username="existing", password=self.password)
        for username, passwords in (
            ("weak", ["123", "123"]),
            ("mismatch", [self.password, "other password"]),
            ("existing", ["A different test password 64!"] * 2),
        ):
            with self.subTest(username=username):
                with patch("accounts.management.commands.createuser.getpass", side_effect=passwords):
                    with self.assertRaises(CommandError):
                        call_command("createuser", username)

        self.assertEqual(get_user_model().objects.count(), 1)
        existing.refresh_from_db()
        self.assertTrue(existing.check_password(self.password))


class AuthenticationTests(TestCase):
    def test_login_renders_shared_base_and_loads_page_assets(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertTemplateUsed(response, "accounts/login.html")
        self.assertTemplateUsed(response, "base.html")
        for asset in ("css/pages/accounts/login.css", "js/pages/accounts/login.js"):
            with self.subTest(asset=asset):
                self.assertContains(response, static(asset))
                self.assertIsNotNone(finders.find(asset))

    def test_login_and_logout(self):
        user = get_user_model().objects.create_user(username="student", password="test-password")
        home_url = reverse("accounts:home")
        login_url = reverse("accounts:login")
        logout_url = reverse("accounts:logout")

        self.assertRedirects(self.client.get(home_url), f"{login_url}?next={home_url}")
        response = self.client.post(login_url, {"username": user.username, "password": "wrong"})
        self.assertTrue(response.context["form"].errors)
        self.assertContains(response, "Tidak bisa masuk.")
        self.assertContains(response, 'value="student"')
        self.assertNotContains(response, 'value="wrong"')

        response = self.client.post(
            login_url, {"username": user.username, "password": "test-password"}
        )
        self.assertRedirects(response, home_url)
        home_response = self.client.get(home_url)
        self.assertContains(home_response, user.username)
        self.assertTemplateUsed(home_response, "base.html")
        self.assertNotContains(home_response, static("css/pages/accounts/login.css"))
        self.assertNotContains(home_response, static("js/pages/accounts/login.js"))
        self.assertEqual(self.client.get(logout_url).status_code, 405)
        self.assertRedirects(self.client.post(logout_url), login_url)
        self.assertRedirects(self.client.get(home_url), f"{login_url}?next={home_url}")

    def test_login_and_logout_posts_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("accounts:login")).status_code, 403)
        self.assertEqual(client.post(reverse("accounts:logout")).status_code, 403)

    def test_admin_lands_on_provider_settings(self):
        admin = get_user_model().objects.create_superuser(
            username="admin", password="test-password"
        )
        settings_url = reverse("ai_providers:settings")
        response = self.client.post(
            reverse("accounts:login"), {"username": admin.username, "password": "test-password"}
        )
        self.assertRedirects(response, settings_url)
        self.assertRedirects(self.client.get(reverse("accounts:home")), settings_url)


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = get_user_model().objects.create_user(username="student")
        cls.other = get_user_model().objects.create_user(username="other-student")

    def test_dashboard_reports_owned_packages_and_uses_latest_attempt_progress(self):
        material = self.student.materials.create()
        material.files.create(
            original_filename="Aljabar.pdf", storage_key="materials/aljabar.pdf",
            content_type=MaterialFile.ContentType.PDF, size_bytes=128,
        )
        quiz = material.quizzes.create(title="Aljabar", question_model="example/questions")
        quiz.questions.create(position=1, text="Pertanyaan satu")
        quiz.questions.create(position=2, text="Pertanyaan dua")
        quiz.attempts.create(
            total_questions=2, answered_count=2, correct_count=1, submitted_at=timezone.now()
        )
        quiz.attempts.create(total_questions=2, answered_count=1)
        second = material.quizzes.create(title="Pecahan", question_model="example/questions")
        second.attempts.create(
            total_questions=4, answered_count=4, correct_count=1, submitted_at=timezone.now()
        )

        private_material = self.other.materials.create()
        private_material.files.create(
            original_filename="Pribadi.pdf", storage_key="materials/private.pdf",
            content_type=MaterialFile.ContentType.PDF, size_bytes=128,
        )
        private_quiz = private_material.quizzes.create(title="Paket privat", question_model="example/questions")
        private_quiz.attempts.create(
            total_questions=1, answered_count=1, correct_count=1, submitted_at=timezone.now()
        )

        self.client.force_login(self.student)
        response = self.client.get(reverse("accounts:home"))
        self.assertEqual(response.context["material_count"], 1)
        self.assertEqual(response.context["quiz_page"].paginator.count, 2)
        self.assertEqual(response.context["average_score"], 37.5)
        self.assertContains(response, "1 dari 2 soal dijawab")
        self.assertContains(response, "Sedang dikerjakan")
        self.assertContains(response, "Selesai")
        self.assertNotContains(response, "Paket privat")
        self.assertNotContains(response, "Pribadi.pdf")

    def test_empty_dashboard_and_unattempted_package(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("accounts:home"))
        self.assertContains(response, "Belum ada skor")
        self.assertContains(response, "Belum ada paket soal.")

        material = self.student.materials.create()
        material.files.create(
            original_filename="Aljabar.pdf", storage_key="materials/aljabar.pdf",
            content_type=MaterialFile.ContentType.PDF, size_bytes=128,
        )
        quiz = material.quizzes.create(title="Aljabar", question_model="example/questions")
        quiz.questions.create(position=1, text="Pertanyaan satu")
        response = self.client.get(reverse("accounts:home"))
        self.assertContains(response, "0 dari 1 soal dijawab")
        self.assertContains(response, "Belum dimulai")
        self.assertContains(response, "Belum ada skor")
