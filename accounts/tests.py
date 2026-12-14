from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.test import Client, TestCase
from django.urls import reverse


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
