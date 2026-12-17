from uuid import uuid4

from django import forms

from materials.models import Material

from .models import Quiz, QuizLanguage


class SourceChoiceField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, material):
        return f"{material.display_title} · {len(material.files.all())} file"


class GenerateQuizForm(forms.Form):
    title = forms.CharField(label="Judul paket soal", max_length=200)
    materials = SourceChoiceField(
        label="Materi sumber",
        queryset=Material.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"invalid_choice": "Pilih materi yang ada di daftar Anda."},
    )
    prompt_style = forms.ChoiceField(
        label="Jenis soal", choices=Quiz.PromptStyle.choices, widget=forms.RadioSelect,
        initial=Quiz.PromptStyle.THEORY,
    )
    count = forms.IntegerField(label="Jumlah soal", initial=10, min_value=1, max_value=20)
    question_language = forms.ChoiceField(
        label="Bahasa soal dan pilihan jawaban", choices=QuizLanguage.choices,
        initial=QuizLanguage.INDONESIAN, required=False,
    )
    explanation_language = forms.ChoiceField(
        label="Bahasa penjelasan", choices=QuizLanguage.choices,
        initial=QuizLanguage.INDONESIAN, required=False,
    )
    token = forms.UUIDField(initial=uuid4, widget=forms.HiddenInput)

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["materials"].queryset = user.materials.prefetch_related("files").order_by("pk")

    def clean(self):
        cleaned_data = super().clean()
        for name in ("question_language", "explanation_language"):
            if cleaned_data.get(name) == "":
                cleaned_data[name] = QuizLanguage.INDONESIAN
        return cleaned_data
