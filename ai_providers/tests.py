from cryptography.fernet import Fernet
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from .models import OpenRouterSettings


class OpenRouterAdminTests(TestCase):
    add_url = reverse("admin:ai_providers_openroutersettings_add")
    change_url = reverse("admin:ai_providers_openroutersettings_change", args=[1])
    model_ids = {
        "vision_model": "provider/vision",
        "question_model": "provider/questions:free",
    }

    def setUp(self):
        self.enterContext(
            self.settings(AI_CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode())
        )
        self.client.force_login(
            get_user_model().objects.create_superuser(username="admin")
        )

    def test_create_encrypts_key_and_change_form_does_not_show_it(self):
        secret = "test-openrouter-api-key"
        response = self.client.post(self.add_url, {**self.model_ids, "api_key": secret})
        self.assertEqual(response.status_code, 302)

        configuration = OpenRouterSettings.objects.get()
        self.assertEqual(configuration.get_api_key(), secret)
        self.assertNotIn(secret, configuration.encrypted_api_key)
        self.assertEqual(configuration.vision_model, self.model_ids["vision_model"])
        self.assertEqual(configuration.question_model, self.model_ids["question_model"])

        response = self.client.get(self.change_url)
        self.assertNotContains(response, secret)
        self.assertNotContains(response, configuration.encrypted_api_key)
        self.assertEqual(self.client.get(self.add_url).status_code, 403)

    def test_models_can_match_and_key_can_be_kept_or_replaced(self):
        self.client.post(self.add_url, {**self.model_ids, "api_key": "old-key"})
        configuration = OpenRouterSettings.objects.get()
        ciphertext = configuration.encrypted_api_key
        models = dict.fromkeys(self.model_ids, "provider/shared-model")

        response = self.client.post(self.change_url, {**models, "api_key": ""})
        self.assertEqual(response.status_code, 302)
        configuration.refresh_from_db()
        self.assertEqual(configuration.encrypted_api_key, ciphertext)
        self.assertEqual(configuration.vision_model, configuration.question_model)

        response = self.client.post(self.change_url, {**models, "api_key": "new-key"})
        self.assertEqual(response.status_code, 302)
        configuration.refresh_from_db()
        self.assertEqual(configuration.get_api_key(), "new-key")
        self.assertNotEqual(configuration.encrypted_api_key, ciphertext)

    def test_rejects_missing_key_and_invalid_model_id(self):
        response = self.client.post(
            self.add_url, {**self.model_ids, "api_key": "", "vision_model": "invalid"}
        )
        form = response.context["adminform"].form
        self.assertFormError(form, "api_key", "Enter an OpenRouter API key.")
        self.assertFormError(
            form, "vision_model", "Enter an OpenRouter model ID in the form provider/model."
        )
        self.assertFalse(OpenRouterSettings.objects.exists())

    def test_rejects_saving_a_key_when_encryption_is_unconfigured(self):
        with self.settings(AI_CREDENTIALS_ENCRYPTION_KEY=""):
            response = self.client.post(
                self.add_url, {**self.model_ids, "api_key": "test-key"}
            )
        self.assertFormError(
            response.context["adminform"].form,
            "api_key",
            "Set AI_CREDENTIALS_ENCRYPTION_KEY to a valid Fernet key.",
        )
        self.assertFalse(OpenRouterSettings.objects.exists())

    def test_staff_without_permission_cannot_access_configuration(self):
        staff = get_user_model().objects.create_user(username="staff", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(self.add_url).status_code, 403)

    def test_database_requires_the_singleton_id_and_an_encrypted_key(self):
        configuration = OpenRouterSettings(id=2, **self.model_ids)
        configuration.set_api_key("test-key")
        with self.assertRaises(IntegrityError), transaction.atomic():
            configuration.save()

        with self.assertRaises(IntegrityError), transaction.atomic():
            OpenRouterSettings.objects.create(**self.model_ids)


class ProviderSettingsTests(TestCase):
    url = reverse("ai_providers:settings")
    model_ids = {"vision_model": "provider/vision", "question_model": "provider/questions"}

    def test_anonymous_requests_redirect_to_login_and_users_cannot_read_or_write(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('accounts:login')}?next={self.url}")
        for is_staff in (False, True):
            with self.subTest(is_staff=is_staff):
                user = get_user_model().objects.create_user(username=f"user-{is_staff}", is_staff=is_staff)
                self.client.force_login(user)
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(self.client.post(self.url, self.model_ids).status_code, 403)
        self.assertFalse(OpenRouterSettings.objects.exists())

    def test_staff_with_both_configuration_permissions_can_access_without_being_superuser(self):
        staff = get_user_model().objects.create_user(username="provider-staff", is_staff=True)
        for action in ("add", "change"):
            staff.user_permissions.add(
                Permission.objects.get(
                    content_type__app_label="ai_providers", codename=f"{action}_openroutersettings"
                )
            )
        self.client.force_login(staff)
        self.assertContains(self.client.get(self.url), "Belum dikonfigurasi")

    def test_rejects_invalid_configuration_and_missing_csrf(self):
        admin = get_user_model().objects.create_superuser(username="provider-admin")
        client = Client(enforce_csrf_checks=True)
        client.force_login(admin)
        self.assertEqual(client.post(self.url, self.model_ids).status_code, 403)
        self.client.force_login(admin)
        response = self.client.post(self.url, {**self.model_ids, "vision_model": "invalid"})
        form = response.context["form"]
        self.assertTrue(form.fields["api_key"].required)
        self.assertFormError(form, "api_key", "Masukkan API key OpenRouter.")
        self.assertFormError(
            form, "vision_model", "Masukkan ID model vision dalam format provider/model."
        )
        self.assertFalse(OpenRouterSettings.objects.exists())

    def test_admin_can_create_and_update_without_disclosing_or_resetting_the_key(self):
        self.enterContext(self.settings(AI_CREDENTIALS_ENCRYPTION_KEY=Fernet.generate_key().decode()))
        self.client.force_login(get_user_model().objects.create_superuser(username="provider-admin"))
        secret = "private-test-key"
        response = self.client.post(self.url, {**self.model_ids, "api_key": secret}, follow=True)
        self.assertRedirects(response, self.url)
        configuration = OpenRouterSettings.objects.get()
        self.assertEqual(configuration.get_api_key(), secret)
        ciphertext = configuration.encrypted_api_key

        self.assertContains(response, "Pengaturan OpenRouter tersimpan.")
        self.assertContains(response, "Konfigurasi tersimpan")
        self.assertFalse(response.context["form"].fields["api_key"].required)
        self.assertNotContains(response, secret)
        self.assertNotContains(response, ciphertext)
        self.assertIn("no-store", response.headers["Cache-Control"])

        new_models = {**self.model_ids, "vision_model": "provider/new-vision"}
        self.assertRedirects(self.client.post(self.url, new_models), self.url)
        configuration.refresh_from_db()
        self.assertEqual(configuration.vision_model, new_models["vision_model"])
        self.assertEqual(configuration.encrypted_api_key, ciphertext)

        self.assertRedirects(self.client.post(self.url, {**new_models, "api_key": "new-key"}), self.url)
        configuration.refresh_from_db()
        self.assertEqual(configuration.get_api_key(), "new-key")
