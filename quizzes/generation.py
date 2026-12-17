import json
import logging

from cryptography.fernet import InvalidToken
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.files.storage import storages
from django.db import IntegrityError, transaction
from django.views.decorators.debug import sensitive_variables

from ai_providers.models import OpenRouterSettings
from ai_providers.openrouter import OpenRouterClient, OpenRouterError, OpenRouterTruncatedError
from materials.models import Material
from materials.storage import MATERIAL_STORAGE_ERRORS

from .models import AdditionalQuizSource, AnswerChoice, Question, Quiz
from .prompts import ANSWER_IDS, PROMPT_VERSION, question_instructions, quiz_schema


logger = logging.getLogger(__name__)
MAX_SOURCE_FILES = 10
MAX_SOURCE_BYTES = 10 * 1024 * 1024


class QuizGenerationError(Exception):
    pass


@sensitive_variables()
def _read_sources(materials):
    files = [file for material in materials for file in material.files.all()]
    if any(not material.files.all() for material in materials):
        raise QuizGenerationError("Setiap materi yang dipilih harus punya file sumber.")
    if len(files) > MAX_SOURCE_FILES or sum(file.size_bytes for file in files) > MAX_SOURCE_BYTES:
        raise QuizGenerationError("Pilih paling banyak 10 file dengan ukuran total maksimal 10 MB.")

    attachments = []
    remaining = MAX_SOURCE_BYTES
    try:
        for file in files:
            with storages["private_materials"].open(file.storage_key, "rb") as stream:
                content = stream.read(remaining + 1)
            if not content or len(content) > remaining:
                raise QuizGenerationError("File sumber kosong atau ukurannya melebihi batas.")
            attachments.append((file.content_type, content))
            remaining -= len(content)
    except MATERIAL_STORAGE_ERRORS as error:
        logger.warning("Could not read private quiz sources (%s)", type(error).__name__)
        raise QuizGenerationError("Salah satu file sumber tidak bisa dibaca. Periksa materi Anda.") from None
    return attachments


def _valid_text(value, maximum):
    return isinstance(value, str) and 0 < len(value.strip()) <= maximum and "\x00" not in value


def _normalize(value):
    return " ".join(value.casefold().split())


@sensitive_variables()
def _validated_questions(reply, count):
    error = "AI tidak mengembalikan soal yang lengkap dan valid. Coba lagi."
    try:
        payload = json.loads(reply)
    except (ValueError, RecursionError):
        raise QuizGenerationError(error) from None
    questions = payload.get("questions") if isinstance(payload, dict) else None
    if not isinstance(questions, list) or len(questions) != count:
        raise QuizGenerationError(error)

    seen = set()
    for question in questions:
        if not isinstance(question, dict):
            raise QuizGenerationError(error)
        text = question.get("text")
        explanation = question.get("explanation")
        choices = question.get("choices")
        correct = question.get("correct")
        if (
            not _valid_text(text, 1600)
            or not _valid_text(explanation, 2000)
            or not isinstance(choices, dict)
            or choices.keys() != set(ANSWER_IDS)
            or not all(_valid_text(choice, 600) for choice in choices.values())
            or correct not in ANSWER_IDS
            or len({_normalize(choice) for choice in choices.values()}) != len(ANSWER_IDS)
            or _normalize(text) in seen
        ):
            raise QuizGenerationError(error)
        seen.add(_normalize(text))
    return questions


@transaction.atomic
@sensitive_variables()
def _persist(user, materials, config, questions, *, title, prompt_style, token, question_language, explanation_language):
    revisions = {material.pk: material.updated_at for material in materials}
    current = dict(
        Material.objects.select_for_update().filter(pk__in=revisions, owner=user)
        .order_by("pk").values_list("pk", "updated_at")
    )
    if current != revisions:
        raise QuizGenerationError("Materi berubah ketika soal dibuat. Pilih materi dan coba lagi.")

    quiz = Quiz.objects.create(
        material=materials[0], title=title,
        vision_model=config.vision_model, question_model=config.question_model,
        question_language=question_language, explanation_language=explanation_language,
        prompt_style=prompt_style, prompt_version=PROMPT_VERSION, generation_token=token,
    )
    AdditionalQuizSource.objects.bulk_create([
        AdditionalQuizSource(quiz=quiz, material=material) for material in materials[1:]
    ])
    records = Question.objects.bulk_create([
        Question(quiz=quiz, position=position, text=item["text"].strip(), explanation=item["explanation"].strip())
        for position, item in enumerate(questions, start=1)
    ])
    AnswerChoice.objects.bulk_create([
        AnswerChoice(question=record, position=position, text=item["choices"][key].strip(), is_correct=key == item["correct"])
        for record, item in zip(records, questions)
        for position, key in enumerate(ANSWER_IDS, start=1)
    ])
    return quiz


@sensitive_variables()
def generate_quiz(user, *, materials, title, prompt_style, count, token, question_language, explanation_language):
    existing = Quiz.objects.filter(material__owner=user, generation_token=token).first()
    if existing:
        return existing

    lock = f"quiz-generation:{user.pk}"
    if not cache.add(lock, str(token), timeout=120):
        raise QuizGenerationError("Paket soal sedang dibuat. Tunggu sampai proses sebelumnya selesai.")

    try:
        config = OpenRouterSettings.objects.first()
        if config is None:
            raise QuizGenerationError("Pembuatan soal belum tersedia. Hubungi admin untuk mengatur OpenRouter.")
        try:
            client = OpenRouterClient(config.get_api_key())
        except (InvalidToken, ImproperlyConfigured):
            raise QuizGenerationError("Konfigurasi OpenRouter belum bisa dipakai. Hubungi admin.") from None

        materials = list(materials)
        attachments = _read_sources(materials)
        try:
            source = client.read_materials(config.vision_model, attachments)
            if not source.strip() or source.strip() == "MATERI_TIDAK_TERBACA":
                raise QuizGenerationError("Isi materi tidak terbaca. Coba pilih file yang lebih jelas.")
            reply = client.generate_questions(
                config.question_model,
                question_instructions(prompt_style, count, question_language, explanation_language),
                source, quiz_schema(count),
            )
        except OpenRouterError as error:
            logger.warning("OpenRouter quiz generation failed for user %s (%s)", user.pk, str(error))
            if isinstance(error, OpenRouterTruncatedError):
                if error.stage == "read_materials":
                    raise QuizGenerationError("Ringkasan AI terpotong. Pilih lebih sedikit materi dan coba lagi.") from None
                raise QuizGenerationError("Soal dari AI masih terpotong. Kurangi jumlah soal dan coba lagi.") from None
            raise QuizGenerationError("OpenRouter tidak berhasil memproses permintaan. Coba lagi nanti.") from None

        questions = _validated_questions(reply, count)
        try:
            return _persist(
                user, materials, config, questions,
                title=title, prompt_style=prompt_style, token=token,
                question_language=question_language, explanation_language=explanation_language,
            )
        except IntegrityError:
            existing = Quiz.objects.filter(material__owner=user, generation_token=token).first()
            if existing:
                return existing
            raise
    finally:
        if cache.get(lock) == str(token):
            cache.delete(lock)
