from django.conf import settings
from django.db import models


class Material(models.Model):
    class ContentType(models.TextChoices):
        PDF = "application/pdf", "PDF"
        JPEG = "image/jpeg", "JPEG"
        PNG = "image/png", "PNG"
        WEBP = "image/webp", "WebP"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="materials",
        db_index=False,
    )
    original_filename = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=512, unique=True)
    content_type = models.CharField(max_length=32, choices=ContentType.choices)
    size_bytes = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["owner", "-created_at"], name="material_owner_recent")
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    content_type__in=["application/pdf", "image/jpeg", "image/png", "image/webp"]
                ),
                name="material_supported_content_type",
            ),
            models.CheckConstraint(
                condition=models.Q(size_bytes__gt=0), name="material_positive_size"
            ),
            models.CheckConstraint(
                condition=~models.Q(storage_key="") & ~models.Q(original_filename=""),
                name="material_file_metadata_present",
            ),
        ]
