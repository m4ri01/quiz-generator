from cryptography.fernet import Fernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.validators import RegexValidator
from django.db import models
from django.views.decorators.debug import sensitive_variables


validate_model_id = RegexValidator(
    regex=r"^[^\s/]+/[^\s/]+\Z",
    message="Enter an OpenRouter model ID in the form provider/model.",
)


class OpenRouterSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    encrypted_api_key = models.TextField(editable=False)
    vision_model = models.CharField(
        max_length=200,
        validators=[validate_model_id],
        help_text="OpenRouter model ID that accepts image input.",
    )
    question_model = models.CharField(
        max_length=200,
        validators=[validate_model_id],
        help_text="OpenRouter model ID for generating questions from text.",
    )

    class Meta:
        verbose_name = "OpenRouter configuration"
        verbose_name_plural = "OpenRouter configuration"
        constraints = [
            models.CheckConstraint(condition=models.Q(id=1), name="openrouter_singleton"),
            models.CheckConstraint(
                condition=~models.Q(encrypted_api_key=""),
                name="openrouter_api_key_present",
            ),
        ]

    def __str__(self):
        return "OpenRouter configuration"

    @staticmethod
    @sensitive_variables()
    def _cipher():
        try:
            return Fernet(settings.AI_CREDENTIALS_ENCRYPTION_KEY.encode("ascii"))
        except ValueError:
            raise ImproperlyConfigured(
                "Set AI_CREDENTIALS_ENCRYPTION_KEY to a valid Fernet key."
            ) from None

    @sensitive_variables("api_key")
    def set_api_key(self, api_key):
        self.encrypted_api_key = self._cipher().encrypt(api_key.encode()).decode("ascii")

    def get_api_key(self):
        return self._cipher().decrypt(self.encrypted_api_key.encode("ascii")).decode()
