import logging
from uuid import uuid4

from cryptography.fernet import InvalidToken
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.views.decorators.debug import sensitive_variables

from ai_providers.models import OpenRouterSettings
from ai_providers.openrouter import OpenRouterClient, OpenRouterError

from .models import QuestionExplanation
from .prompts import EXPLANATION_VERSION, explanation_instructions, question_context


logger = logging.getLogger(__name__)


@sensitive_variables()
def get_explanation(question):
    quiz_id = question.attempt.quiz_id
    language = question.attempt.quiz.explanation_language
    lookup = {"quiz_id": quiz_id, "question_key": question.explanation_key, "language": language}
    previous = QuestionExplanation.objects.filter(**lookup).first()
    if previous is not None:
        return previous

    lock = f"practice-explanation:{quiz_id}:{question.explanation_key}:{language}"
    token = uuid4().hex
    if not cache.add(lock, token, timeout=75):
        raise ValidationError("Penjelasan sedang dibuat. Coba buka lagi sebentar lagi.")

    try:
        previous = QuestionExplanation.objects.filter(**lookup).first()
        if previous is not None:
            return previous
        config = OpenRouterSettings.objects.first()
        if config is None:
            raise ValidationError("Penjelasan AI belum tersedia. Hubungi admin untuk mengatur OpenRouter.")
        try:
            client = OpenRouterClient(config.get_api_key())
            text = client.explain_answer(config.question_model, explanation_instructions(language), question_context(question))
        except (InvalidToken, ImproperlyConfigured, OpenRouterError) as error:
            logger.warning("Explanation failed for quiz %s (%s)", quiz_id, type(error).__name__)
            raise ValidationError("Penjelasan belum bisa dibuat. Coba lagi nanti.") from None
        text = text.strip()
        if not text or len(text) > 6000 or "\x00" in text:
            raise ValidationError("Penjelasan AI tidak lengkap. Coba lagi.")

        saved, _ = QuestionExplanation.objects.get_or_create(**lookup, defaults={
            "text": text, "model_id": config.question_model, "prompt_version": EXPLANATION_VERSION,
        })
        return saved
    finally:
        if cache.get(lock) == token:
            cache.delete(lock)
