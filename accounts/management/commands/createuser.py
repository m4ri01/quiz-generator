import warnings
from getpass import GetPassWarning, getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.views.decorators.debug import sensitive_variables


class Command(BaseCommand):
    help = "Create a regular user who can sign in to Question Generator."
    requires_migrations_checks = True

    def add_arguments(self, parser):
        parser.add_argument("username", help="Username for the new account")

    @sensitive_variables()
    def handle(self, *args, **options):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                password = getpass("Kata sandi: ")
                confirmation = getpass("Ulangi kata sandi: ")
        except (EOFError, KeyboardInterrupt, GetPassWarning):
            raise CommandError("Gunakan terminal interaktif untuk membuat akun.") from None

        form = UserCreationForm({
            "username": options["username"],
            "password1": password,
            "password2": confirmation,
        })
        if not form.is_valid():
            raise CommandError(form.errors.as_text())

        username = form.cleaned_data["username"]
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            if not get_user_model().objects.filter(username=username).exists():
                raise
            raise CommandError("Nama pengguna sudah dipakai.") from None

        self.stdout.write(self.style.SUCCESS(f'Akun "{username}" berhasil dibuat.'))
