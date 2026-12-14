from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from .models import Material


class MaterialTests(TestCase):
    def test_material_requires_a_supported_nonempty_file_and_a_unique_key(self):
        owner = get_user_model().objects.create_user(username="student")
        fields = {
            "owner": owner,
            "original_filename": "notes.pdf",
            "storage_key": "materials/notes.pdf",
            "content_type": Material.ContentType.PDF,
            "size_bytes": 100,
        }
        material = Material.objects.create(**fields)
        self.assertEqual(owner.materials.get(), material)
        with self.assertRaises(ProtectedError):
            owner.delete()

        for changes in (
            {},
            {"storage_key": "materials/empty.pdf", "size_bytes": 0},
            {"storage_key": "materials/notes.txt", "content_type": "text/plain"},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Material.objects.create(**(fields | changes))
