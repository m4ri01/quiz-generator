import os
from runpy import run_path
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.storage import storages
from django.test import SimpleTestCase
from storages.backends.s3 import S3ManifestStaticStorage


class S3SettingsTests(SimpleTestCase):
    def read_settings(self, **environment):
        with patch.dict(os.environ, {
            "DJANGO_SECRET_KEY": "test-key",
            "POSTGRES_DB": "test",
            "POSTGRES_USER": "test",
            "POSTGRES_PASSWORD": "test",
            **environment,
        }, clear=True), patch("dotenv.load_dotenv"):
            return run_path(str(settings.BASE_DIR / "config" / "settings.py"))

    def storage_settings(self, **environment):
        return self.read_settings(**environment)["STORAGES"]

    def test_uses_local_storage_without_bucket_names(self):
        storage = self.storage_settings()
        self.assertEqual(storage["staticfiles"]["BACKEND"].rsplit(".", 1)[1], "StaticFilesStorage")
        self.assertEqual(storage["private_materials"]["OPTIONS"]["location"], settings.MEDIA_ROOT / "private")

    def test_static_and_private_files_use_separate_buckets(self):
        storage = self.storage_settings(
            AWS_STATIC_BUCKET_NAME="test-static",
            AWS_MEDIA_BUCKET_NAME="test-materials",
            AWS_S3_REGION_NAME="ap-northeast-1",
            AWS_STATIC_CUSTOM_DOMAIN="assets.example.com",
        )
        manifest = '{"version":"1.1","paths":{"base.css":"base.123.css"}}'
        with patch.object(S3ManifestStaticStorage, "read_manifest", return_value=manifest), self.settings(DEBUG=False):
            static = storages.create_storage(storage["staticfiles"])
            self.assertEqual(static.bucket_name, "test-static")
            self.assertEqual(static.url("base.css"), "https://assets.example.com/static/base.123.css")

        private = storages.create_storage(storage["private_materials"])
        self.assertEqual(private.bucket_name, "test-materials")
        self.assertEqual(private.location, "private")
        self.assertIsNone(private.default_acl)
        with self.assertRaises(NotImplementedError):
            private.url("materials/notes.pdf")

    def test_rejects_missing_region_and_shared_bucket(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "Set AWS_S3_REGION_NAME"):
            self.storage_settings(AWS_MEDIA_BUCKET_NAME="test-materials")
        with self.assertRaisesMessage(ImproperlyConfigured, "separate S3 buckets"):
            self.storage_settings(
                AWS_STATIC_BUCKET_NAME="test-assets",
                AWS_MEDIA_BUCKET_NAME="test-assets",
                AWS_S3_REGION_NAME="ap-northeast-1",
            )

    def test_garage_uses_path_style_api_and_separate_website_host(self):
        storage = self.storage_settings(
            AWS_STATIC_BUCKET_NAME="test-static",
            AWS_MEDIA_BUCKET_NAME="test-materials",
            AWS_S3_ENDPOINT_URL="http://garage:3900",
            AWS_S3_REGION_NAME="garage",
            AWS_STATIC_CUSTOM_DOMAIN="test-static.web.garage.localhost:3902",
            AWS_STATIC_URL_PROTOCOL="http:",
        )
        with patch.object(S3ManifestStaticStorage, "read_manifest", return_value=None):
            static = storages.create_storage(storage["staticfiles"])
        with self.settings(DEBUG=True):
            self.assertEqual(
                static.url("base.css"),
                "http://test-static.web.garage.localhost:3902/static/base.css",
            )

        system_environment = {
            name: value for name, value in os.environ.items() if not name.startswith("AWS_")
        }
        with patch.dict(os.environ, {
            **system_environment,
            "AWS_ACCESS_KEY_ID": "test-key",
            "AWS_SECRET_ACCESS_KEY": "test-secret",
            "AWS_CONFIG_FILE": os.devnull,
            "AWS_SHARED_CREDENTIALS_FILE": os.devnull,
        }, clear=True):
            private = storages.create_storage(storage["private_materials"])
            signed_url = private.connection.meta.client.generate_presigned_url(
                "get_object", Params={"Bucket": private.bucket_name, "Key": "private/materials/test.pdf"}
            )
        self.assertTrue(signed_url.startswith("http://garage:3900/test-materials/private/materials/test.pdf?"))
        self.assertIn("%2Fgarage%2Fs3%2Faws4_request", signed_url)
        self.assertEqual(static.endpoint_url, private.endpoint_url)
        self.assertEqual(static.client_config.s3["addressing_style"], "path")

    def test_custom_static_endpoint_requires_a_website_host(self):
        with self.assertRaisesMessage(ImproperlyConfigured, "Set AWS_STATIC_CUSTOM_DOMAIN"):
            self.storage_settings(
                AWS_STATIC_BUCKET_NAME="test-static",
                AWS_S3_ENDPOINT_URL="http://garage:3900",
                AWS_S3_REGION_NAME="garage",
            )

    def test_production_settings_use_https_and_persistent_storage_paths(self):
        static_root = settings.BASE_DIR / "production-static"
        media_root = settings.BASE_DIR / "production-media"
        production = self.read_settings(
            DJANGO_DEBUG="0",
            DJANGO_ALLOWED_HOSTS="quiz.example.com, www.quiz.example.com",
            DJANGO_STATIC_ROOT=str(static_root),
            DJANGO_MEDIA_ROOT=str(media_root),
        )
        self.assertFalse(production["DEBUG"])
        self.assertEqual(production["ALLOWED_HOSTS"], ["quiz.example.com", "www.quiz.example.com"])
        self.assertEqual(production["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertTrue(production["SECURE_SSL_REDIRECT"])
        self.assertTrue(production["SESSION_COOKIE_SECURE"])
        self.assertTrue(production["CSRF_COOKIE_SECURE"])
        self.assertEqual(production["STATIC_ROOT"], static_root)
        self.assertEqual(
            production["STORAGES"]["private_materials"]["OPTIONS"]["location"],
            media_root / "private",
        )
