import re
from pathlib import Path

from django import forms
from PIL import Image

from .models import Material, MaterialFile


MAX_UPLOAD_MIB = 10
MAX_IMAGE_PIXELS = 16_000_000
IMAGE_TYPES = {
    "JPEG": MaterialFile.ContentType.JPEG,
    "PNG": MaterialFile.ContentType.PNG,
    "WEBP": MaterialFile.ContentType.WEBP,
}
EXTENSIONS = {
    ".pdf": MaterialFile.ContentType.PDF,
    ".jpg": MaterialFile.ContentType.JPEG,
    ".jpeg": MaterialFile.ContentType.JPEG,
    ".png": MaterialFile.ContentType.PNG,
    ".webp": MaterialFile.ContentType.WEBP,
}


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MaterialFilesField(forms.FileField):
    def clean(self, data, initial=None):
        clean_file = super().clean
        if not data:
            clean_file(data, initial)
            return []
        uploads = data if isinstance(data, (list, tuple)) else [data]
        return [self._check_file(clean_file(upload)) for upload in uploads]

    def _check_file(self, upload):
        if upload.size > MAX_UPLOAD_MIB * 1024 * 1024:
            raise forms.ValidationError(f"Ukuran file maksimal {MAX_UPLOAD_MIB} MB.")

        expected_type = EXTENSIONS.get(Path(upload.name).suffix.lower())
        if expected_type is None:
            raise forms.ValidationError("Pilih file PDF, JPG, PNG, atau WebP.")

        try:
            if expected_type == MaterialFile.ContentType.PDF:
                self._check_pdf(upload)
            else:
                self._check_image(upload, expected_type)
        finally:
            upload.seek(0)

        return upload, expected_type

    @staticmethod
    def _check_pdf(upload):
        header = upload.read(10)
        upload.seek(max(upload.size - 2048, 0))
        tail = re.search(rb"startxref\s+(\d{1,10})\s+%%EOF\s*\Z", upload.read(2048))
        if (
            not re.match(rb"%PDF-(?:1\.[0-7]|2\.0)[\r\n]", header)
            or tail is None
            or not 0 < int(tail[1]) < upload.size
        ):
            raise forms.ValidationError("Isi file tidak sesuai dengan format PDF.")

    @staticmethod
    def _check_image(upload, expected_type):
        try:
            with Image.open(upload, formats=tuple(IMAGE_TYPES)) as image:
                if IMAGE_TYPES[image.format] != expected_type:
                    raise forms.ValidationError("Format gambar tidak sesuai dengan ekstensi file.")
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise forms.ValidationError("Ukuran gambar maksimal 16 megapiksel.")
                image.load()
        except Image.DecompressionBombError:
            raise forms.ValidationError("Ukuran gambar maksimal 16 megapiksel.") from None
        except (OSError, ValueError, SyntaxError):
            raise forms.ValidationError("File gambar tidak bisa dibaca.") from None


class MaterialUploadForm(forms.ModelForm):
    file = MaterialFilesField(
        label="File materi",
        max_length=255,
        help_text=f"PDF, JPG, PNG, atau WebP. Maksimal {MAX_UPLOAD_MIB} MB per file.",
        widget=MultipleFileInput(attrs={"accept": ",".join(EXTENSIONS)}),
        error_messages={
            "required": "Pilih file materi terlebih dahulu.",
            "empty": "File kosong. Pilih file lain.",
        },
    )

    class Meta:
        model = Material
        fields = ("title", "description", "file")
        labels = {"title": "Judul materi", "description": "Deskripsi singkat"}
        help_texts = {
            "title": "Jika kosong, nama file pertama akan ditampilkan sebagai judul.",
            "description": "Opsional, maksimal 300 karakter.",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class MaterialEditForm(MaterialUploadForm):
    remove_files = forms.ModelMultipleChoiceField(
        queryset=MaterialFile.objects.none(),
        label="File yang ingin dihapus",
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta(MaterialUploadForm.Meta):
        fields = (*MaterialUploadForm.Meta.fields, "remove_files")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["file"].required = False
        self.fields["file"].label = "Tambah file"
        self.fields["remove_files"].queryset = self.instance.files.all()
