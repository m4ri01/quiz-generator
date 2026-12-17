import logging
from functools import partial
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.core.files.storage import storages
from django.db import DatabaseError, transaction

from .models import Material, MaterialFile
from .storage import MATERIAL_STORAGE_ERRORS


logger = logging.getLogger(__name__)


def _delete_stored_files(storage, keys):
    for key in keys:
        try:
            storage.delete(key)
        except MATERIAL_STORAGE_ERRORS as error:
            logger.error("Could not remove private material file %s (%s)", key, type(error).__name__)


def save_material(material, uploads, remove_ids=()):
    storage = storages["private_materials"]
    pending = []
    try:
        for upload, content_type in uploads:
            key = f"materials/{uuid4().hex}{Path(upload.name).suffix.lower()}"
            attachment = MaterialFile(
                original_filename=upload.name,
                storage_key=key,
                content_type=content_type,
                size_bytes=upload.size,
            )
            pending.append(attachment)
            upload.content_type = content_type
            attachment.storage_key = storage.save(key, upload)

        with transaction.atomic():
            if material.pk is None:
                if not pending:
                    raise ValidationError("Pilih setidaknya satu file materi.")
                material.save()
            else:
                locked = Material.objects.select_for_update().get(pk=material.pk)
                remove = locked.files.filter(pk__in=remove_ids)
                keys = list(remove.values_list("storage_key", flat=True))
                if keys and locked.is_used_by_quizzes():
                    raise ValidationError("File sumber masih dipakai oleh paket soal.")
                if not pending and not locked.files.exclude(pk__in=remove_ids).exists():
                    raise ValidationError("Sisakan setidaknya satu file materi.")
                material.save(update_fields=["title", "description", "updated_at"])
                if keys:
                    remove.delete()
                    transaction.on_commit(partial(_delete_stored_files, storage, keys))

            for attachment in pending:
                attachment.material = material
            MaterialFile.objects.bulk_create(pending)
    except (*MATERIAL_STORAGE_ERRORS, DatabaseError, Material.DoesNotExist, ValidationError):
        _delete_stored_files(storage, [attachment.storage_key for attachment in pending])
        raise
    return material


@transaction.atomic
def delete_material(material):
    locked = Material.objects.select_for_update().get(pk=material.pk)
    keys = list(locked.files.values_list("storage_key", flat=True))
    locked.delete()
    transaction.on_commit(partial(_delete_stored_files, storages["private_materials"], keys))
