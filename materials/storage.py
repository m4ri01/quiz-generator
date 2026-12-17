from django.core.files.storage import FileSystemStorage


class PrivateMaterialStorage(FileSystemStorage):
    def url(self, name):
        raise NotImplementedError("Uploaded materials do not have public URLs.")
