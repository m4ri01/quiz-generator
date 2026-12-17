from django.conf import settings
from django.db import models


class Material(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="materials",
        db_index=False,
    )
    title = models.CharField(max_length=150, blank=True)
    description = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def display_title(self):
        if self.title:
            return self.title
        try:
            return self.files.all()[0].original_filename
        except IndexError:
            return "Materi"

    def is_used_by_quizzes(self):
        return self.quizzes.exists() or self.additional_quiz_sources.exists()

    class Meta:
        indexes = [
            models.Index(fields=["owner", "-created_at"], name="material_owner_recent")
        ]


class MaterialFile(models.Model):
    class ContentType(models.TextChoices):
        PDF = "application/pdf", "PDF"
        JPEG = "image/jpeg", "JPEG"
        PNG = "image/png", "PNG"
        WEBP = "image/webp", "WebP"

    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="files")
    original_filename = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=512, unique=True)
    content_type = models.CharField(max_length=32, choices=ContentType.choices)
    size_bytes = models.PositiveBigIntegerField()

    def __str__(self):
        return self.original_filename

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    content_type__in=["application/pdf", "image/jpeg", "image/png", "image/webp"]
                ),
                name="material_file_supported_type",
            ),
            models.CheckConstraint(
                condition=models.Q(size_bytes__gt=0), name="material_file_positive_size"
            ),
            models.CheckConstraint(
                condition=~models.Q(storage_key="") & ~models.Q(original_filename=""),
                name="material_file_names_present",
            ),
        ]
