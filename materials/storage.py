from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import BotoCoreError, ClientError
from django.core.files.storage import FileSystemStorage
from storages.backends.s3 import S3Storage


MATERIAL_STORAGE_ERRORS = (OSError, BotoCoreError, ClientError, S3UploadFailedError)


class PrivateMaterialStorage(FileSystemStorage):
    def url(self, name):
        raise NotImplementedError("Uploaded materials do not have public URLs.")


class PrivateS3MaterialStorage(S3Storage):
    def url(self, name):
        raise NotImplementedError("Uploaded materials do not have public URLs.")
