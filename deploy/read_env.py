import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values


def main(env_path, domain):
    try:
        payload = Path(env_path).read_bytes()
        content = payload.decode("utf-8-sig")
    except (OSError, UnicodeError):
        sys.exit("Create deploy/.env from deploy/.env.example using UTF-8.")

    values = dotenv_values(stream=io.StringIO(content), interpolate=False)
    required = (
        "DJANGO_SECRET_KEY",
        "AI_CREDENTIALS_ENCRYPTION_KEY",
        "POSTGRES_USER",
        "POSTGRES_DB",
        "POSTGRES_PASSWORD",
    )
    for key in required:
        if not values.get(key) or values[key].startswith("replace-with-"):
            sys.exit(f"Set {key} in deploy/.env.")
    if len(values["DJANGO_SECRET_KEY"]) < 50:
        sys.exit("Use at least 50 characters for DJANGO_SECRET_KEY.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}=", values["AI_CREDENTIALS_ENCRYPTION_KEY"]):
        sys.exit("Set AI_CREDENTIALS_ENCRYPTION_KEY to a Fernet key.")
    if values.get("DJANGO_DEBUG") != "0":
        sys.exit("Set DJANGO_DEBUG=0 for deployment.")
    hosts = [host.strip() for host in (values.get("DJANGO_ALLOWED_HOSTS") or "").split(",")]
    if domain not in hosts or "*" in hosts:
        sys.exit("Include the deployment domain explicitly in DJANGO_ALLOWED_HOSTS.")
    if values.get("POSTGRES_HOST", "127.0.0.1") != "127.0.0.1" or values.get("POSTGRES_PORT", "5432") != "5432":
        sys.exit("The playbook configures PostgreSQL at 127.0.0.1:5432.")
    for key in ("POSTGRES_USER", "POSTGRES_DB"):
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", values[key]) or values[key] in {
            "postgres", "template0", "template1",
        }:
            sys.exit(f"Set {key} to a dedicated PostgreSQL application name.")

    endpoint = values.get("AWS_S3_ENDPOINT_URL") or ""
    static_host = values.get("AWS_STATIC_CUSTOM_DOMAIN") or ""
    if (endpoint and urlsplit(endpoint).hostname == domain) or static_host == domain:
        sys.exit("Use a Django site domain separate from the existing S3 host.")
    if values.get("AWS_STATIC_BUCKET_NAME") and values.get("AWS_STATIC_URL_PROTOCOL", "https:") != "https:":
        sys.exit("Use HTTPS for static files in production.")

    admin_keys = ("DJANGO_SUPERUSER_USERNAME", "DJANGO_SUPERUSER_EMAIL", "DJANGO_SUPERUSER_PASSWORD")
    if any(values.get(key) for key in admin_keys) and not all(values.get(key) for key in admin_keys):
        sys.exit("Set all three DJANGO_SUPERUSER variables or leave them blank.")

    print(json.dumps({"settings": values, "checksum": hashlib.sha256(payload).hexdigest()}))


if __name__ == "__main__":
    main(*sys.argv[1:])
