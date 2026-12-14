from django import forms
from django.core.exceptions import ImproperlyConfigured
from django.views.decorators.debug import sensitive_variables

from .models import OpenRouterSettings


class OpenRouterSettingsForm(forms.ModelForm):
    api_key = forms.CharField(
        label="OpenRouter API key",
        required=False,
        max_length=512,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Leave blank when editing to keep the saved API key.",
    )

    class Meta:
        model = OpenRouterSettings
        fields = ("api_key", "vision_model", "question_model")

    @sensitive_variables("api_key")
    def clean_api_key(self):
        api_key = self.cleaned_data["api_key"]
        if not api_key:
            if self.instance._state.adding:
                raise forms.ValidationError("Enter an OpenRouter API key.")
            return

        try:
            self.instance.set_api_key(api_key)
        except ImproperlyConfigured as error:
            raise forms.ValidationError(str(error)) from None

    def save(self, commit=True):
        instance = super().save(commit=False)
        if commit:
            if instance._state.adding:
                instance.save(force_insert=True)
            else:
                # Keep credentials written by another request when only model IDs change.
                updated_fields = [
                    field for field in ("vision_model", "question_model")
                    if field in self.changed_data
                ]
                if "api_key" in self.changed_data:
                    updated_fields.append("encrypted_api_key")
                instance.save(update_fields=updated_fields)
            self.save_m2m()
        return instance


class ProviderSettingsForm(OpenRouterSettingsForm):
    class Meta(OpenRouterSettingsForm.Meta):
        labels = {
            "vision_model": "Model vision",
            "question_model": "Model pembuat soal",
        }
        help_texts = {
            "vision_model": "Pilih model yang mendukung input gambar.",
            "question_model": "Pilih model yang menghasilkan soal dari teks.",
        }
        error_messages = {
            "vision_model": {
                "required": "Masukkan ID model vision.",
                "invalid": "Masukkan ID model vision dalam format provider/model.",
            },
            "question_model": {
                "required": "Masukkan ID model pembuat soal.",
                "invalid": "Masukkan ID model pembuat soal dalam format provider/model.",
            },
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        api_key = self.fields["api_key"]
        api_key.label = "API key OpenRouter"
        api_key.required = self.instance._state.adding
        api_key.error_messages["required"] = "Masukkan API key OpenRouter."
        api_key.help_text = (
            "Masukkan API key dari akun OpenRouter Anda."
            if api_key.required
            else "Kosongkan untuk mempertahankan API key yang tersimpan."
        )
