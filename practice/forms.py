from django import forms


class SubmitAnswersForm(forms.Form):
    def __init__(self, questions, data=None):
        super().__init__(data)
        for question in questions:
            self.fields[f"answer_{question.pk}"] = forms.TypedChoiceField(
                label=question.text, choices=question.choices, coerce=int,
                required=False, empty_value=None, widget=forms.RadioSelect,
                error_messages={"invalid_choice": "Pilih jawaban yang tersedia di soal ini."},
            )
