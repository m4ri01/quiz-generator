from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from botocore.exceptions import ClientError
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.files.storage import storages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.templatetags.static import static
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from .models import Material, MaterialFile


class MaterialTests(TestCase):
    def test_material_requires_a_supported_nonempty_file_and_a_unique_key(self):
        owner = get_user_model().objects.create_user(username="student")
        material = owner.materials.create()
        fields = {
            "material": material,
            "original_filename": "notes.pdf",
            "storage_key": "materials/notes.pdf",
            "content_type": MaterialFile.ContentType.PDF,
            "size_bytes": 100,
        }
        attachment = MaterialFile.objects.create(**fields)
        self.assertEqual(owner.materials.get().files.get(), attachment)
        with self.assertRaises(ProtectedError):
            owner.delete()

        for changes in (
            {},
            {"storage_key": "materials/empty.pdf", "size_bytes": 0},
            {"storage_key": "materials/notes.txt", "content_type": "text/plain"},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    MaterialFile.objects.create(**(fields | changes))


class MaterialUploadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = get_user_model().objects.create_user(username="student")

    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(STORAGES={
            **settings.STORAGES,
            "private_materials": {
                "BACKEND": "materials.storage.PrivateMaterialStorage",
                "OPTIONS": {"location": directory},
            },
        }))
        self.url = reverse("materials:upload")

    def test_upload_page_loads_drop_script_and_keeps_the_native_file_input(self):
        self.client.force_login(self.student)
        response = self.client.get(self.url)
        asset = "js/pages/materials/upload.js"
        self.assertContains(response, static(asset))
        self.assertIsNotNone(finders.find(asset))
        self.assertContains(response, 'type="file" name="file"')
        self.assertContains(response, "multiple")
        self.assertNotContains(response, 'name="created_at"')

    def test_displays_title_description_and_server_upload_date(self):
        self.client.force_login(self.student)
        buffer = BytesIO()
        Image.new("RGB", (12, 12), "white").save(buffer, format="PNG")
        uploaded_at = datetime(2026, 12, 15, 9, 30, tzinfo=timezone.utc)
        with patch("django.db.models.fields.timezone.now", return_value=uploaded_at):
            response = self.client.post(
                self.url,
                {
                    "title": "Aljabar dasar",
                    "description": "Contoh persamaan linear.",
                    "file": SimpleUploadedFile("notes.png", buffer.getvalue()),
                    "created_at": "2000-01-01",
                },
                follow=True,
            )
        self.assertRedirects(response, self.url)
        material = self.student.materials.get()
        self.assertEqual(material.title, "Aljabar dasar")
        self.assertEqual(material.description, "Contoh persamaan linear.")
        self.assertEqual(material.created_at, uploaded_at)
        self.assertContains(response, "Aljabar dasar")
        self.assertContains(response, "Contoh persamaan linear.")
        self.assertContains(response, "15 Desember 2026")
        self.assertNotContains(response, "2000-01-01")

    def test_legacy_material_uses_filename_as_title(self):
        material = self.student.materials.create()
        material.files.create(
            original_filename="notes-lama.pdf",
            storage_key="materials/notes-lama.pdf",
            content_type=MaterialFile.ContentType.PDF,
            size_bytes=100,
        )
        self.client.force_login(self.student)
        self.assertContains(self.client.get(self.url), "<h3>notes-lama.pdf</h3>", html=True)

    def test_uploads_supported_formats_and_keeps_files_private(self):
        self.client.force_login(self.student)
        uploads = [
            self.make_upload("Notes.pdf", "PDF"),
            self.make_upload("Notes.jpg", "JPEG"),
            self.make_upload("Notes.png", "PNG"),
            self.make_upload("Notes.webp", "WEBP"),
        ]
        expected_contents = {upload.name: upload.read() for upload in uploads}
        for upload in uploads:
            upload.seek(0)
        response = self.client.post(self.url, {"file": uploads}, follow=True)
        self.assertRedirects(response, self.url)
        self.assertContains(response, "Materi berhasil diunggah.")
        material = self.student.materials.get()
        self.assertEqual(
            list(material.files.values_list("content_type", flat=True)),
            list(MaterialFile.ContentType.values),
        )
        for attachment in material.files.all():
            with self.subTest(filename=attachment.original_filename):
                content = expected_contents[attachment.original_filename]
                self.assertEqual(attachment.size_bytes, len(content))
                self.assertRegex(attachment.storage_key, r"^materials/[a-f0-9]{32}\.[a-z]+$")
                path = storages["private_materials"].path(attachment.storage_key)
                self.assertEqual(Path(path).read_bytes(), content)
                self.assertEqual(self.client.get(f"/media/private/{attachment.storage_key}").status_code, 404)

        response = self.client.get(reverse("accounts:home"))
        self.assertEqual(response.context["material_count"], 1)
        other_student = get_user_model().objects.create_user(username="different-student")
        self.client.force_login(other_student)
        self.assertNotContains(self.client.get(self.url), "Notes.pdf")

    def test_rejects_unsupported_corrupt_and_oversized_uploads(self):
        self.client.force_login(self.student)
        for filename, content, error in (
            ("notes.txt", b"hello", "Pilih file PDF, JPG, PNG, atau WebP."),
            ("notes.pdf", b"%PDF-1.7\nhello", "Isi file tidak sesuai dengan format PDF."),
            ("notes.png", b"corrupt image", "File gambar tidak bisa dibaca."),
            ("large.pdf", b"x" * (10 * 1024 * 1024 + 1), "Ukuran file maksimal 10 MB."),
        ):
            with self.subTest(filename=filename):
                response = self.client.post(self.url, {"file": SimpleUploadedFile(filename, content)})
                self.assertFormError(response.context["form"], "file", error)
        self.assertFalse(Material.objects.exists())

    def test_requires_login_and_csrf(self):
        self.assertRedirects(self.client.post(self.url), f"{reverse('accounts:login')}?next={self.url}")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        self.assertEqual(client.post(self.url).status_code, 403)

    def test_database_failure_cleans_up_saved_file(self):
        self.client.force_login(self.student)
        with patch("materials.services.MaterialFile.objects.bulk_create", side_effect=DatabaseError), self.assertLogs("materials.views", "ERROR"):
            response = self.client.post(
                self.url, {"file": [self.make_upload("notes.png"), self.make_upload("more.jpg", "JPEG")]}
            )
        self.assertFormError(response.context["form"], "file", "File belum tersimpan. Coba unggah lagi.")
        self.assertEqual(storages["private_materials"].listdir("materials")[1], [])
        self.assertFalse(Material.objects.exists())

    def test_s3_upload_failure_returns_form_error(self):
        self.client.force_login(self.student)
        error = ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")
        storage = storages["private_materials"]
        with patch.object(storage, "save", side_effect=error) as save, self.assertLogs("materials.views", "ERROR"):
            response = self.client.post(self.url, {"file": self.make_upload("notes.png")})
        self.assertFormError(response.context["form"], "file", "File belum tersimpan. Coba unggah lagi.")
        self.assertEqual(save.call_args.args[1].content_type, "image/png")
        self.assertFalse(Material.objects.exists())

    @staticmethod
    def make_upload(name, image_format="PNG"):
        buffer = BytesIO()
        Image.new("RGB", (12, 12), "white").save(buffer, format=image_format)
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="text/plain")

    def test_edit_replaces_an_attachment_and_preserves_upload_date(self):
        self.client.force_login(self.student)
        self.client.post(self.url, {"title": "Awal", "file": self.make_upload("old.png")})
        material = self.student.materials.get()
        old = material.files.get()
        uploaded_at = material.created_at
        url = reverse("materials:edit", args=[material.pk])

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url, {
                "title": "Judul baru", "description": "Catatan baru",
                "remove_files": [old.pk], "file": self.make_upload("replacement.pdf", "PDF"),
            })
        self.assertRedirects(response, self.url)
        material.refresh_from_db()
        self.assertEqual(material.title, "Judul baru")
        self.assertEqual(material.description, "Catatan baru")
        self.assertEqual(material.created_at, uploaded_at)
        self.assertEqual(material.files.get().original_filename, "replacement.pdf")
        self.assertFalse(storages["private_materials"].exists(old.storage_key))

    def test_rejects_removing_last_attachment_or_another_materials_attachment(self):
        self.client.force_login(self.student)
        for name in ("first.png", "second.png"):
            self.client.post(self.url, {"title": name, "file": self.make_upload(name)})
        current = self.student.materials.get(title="first.png")
        other = self.student.materials.get(title="second.png")
        url = reverse("materials:edit", args=[current.pk])
        response = self.client.post(url, {"remove_files": [current.files.get().pk]})
        self.assertContains(response, "Sisakan setidaknya satu file materi.")
        response = self.client.post(url, {"remove_files": [other.files.get().pk]})
        self.assertIn("remove_files", response.context["form"].errors)
        self.assertEqual(current.files.count(), 1)
        self.assertEqual(other.files.count(), 1)

    def test_edit_and_delete_are_owner_only_and_deletion_needs_post(self):
        self.client.force_login(self.student)
        self.client.post(self.url, {"file": [self.make_upload("a.png"), self.make_upload("b.png")]})
        material = self.student.materials.get()
        keys = list(material.files.values_list("storage_key", flat=True))
        edit_url = reverse("materials:edit", args=[material.pk])
        delete_url = reverse("materials:delete", args=[material.pk])
        other = get_user_model().objects.create_user(username="another-student")
        self.client.force_login(other)
        for url in (edit_url, delete_url):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url).status_code, 404)

        self.client.force_login(self.student)
        self.assertContains(self.client.get(delete_url), "Hapus materi")
        self.assertTrue(self.student.materials.filter(pk=material.pk).exists())
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.student)
        self.assertEqual(csrf_client.post(delete_url).status_code, 403)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertRedirects(self.client.post(delete_url), self.url)
        self.assertFalse(Material.objects.exists())
        self.assertFalse(MaterialFile.objects.exists())
        self.assertFalse(any(storages["private_materials"].exists(key) for key in keys))

    def test_preserves_source_attachments_used_by_a_quiz(self):
        self.client.force_login(self.student)
        self.client.post(self.url, {"file": self.make_upload("source.png")})
        material = self.student.materials.get()
        attachment = material.files.get()
        material.quizzes.create(title="Latihan", question_model="example/questions")
        delete_url = reverse("materials:delete", args=[material.pk])
        self.assertContains(self.client.post(delete_url), "masih dipakai", status_code=409)
        edit_url = reverse("materials:edit", args=[material.pk])
        self.assertContains(
            self.client.post(edit_url, {"remove_files": [attachment.pk]}),
            "File sumber masih dipakai",
        )
        self.assertTrue(storages["private_materials"].exists(attachment.storage_key))

    def test_rejects_whole_upload_when_one_file_is_invalid(self):
        self.client.force_login(self.student)
        response = self.client.post(self.url, {
            "file": [self.make_upload("valid.png"), SimpleUploadedFile("invalid.pdf", b"not a PDF")],
        })
        self.assertFormError(response.context["form"], "file", "Isi file tidak sesuai dengan format PDF.")
        self.assertFalse(Material.objects.exists())
        self.assertFalse(MaterialFile.objects.exists())
