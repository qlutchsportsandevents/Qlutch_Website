from .base import *  # noqa: F403

SECRET_KEY = "test-only-key-long-enough-for-hs256-signing"
DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# WhiteNoise warns when STATIC_ROOT doesn't exist; tests never serve static files.
MIDDLEWARE = [m for m in MIDDLEWARE if not m.startswith("whitenoise.")]  # noqa: F405

# Emails are collected in django.core.mail.outbox, whatever .env says.
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
SEND_ALERTS = True
ALERT_EMAILS = ["staff@qlutch.test"]
DEFAULT_FROM_EMAIL = "Qlutch <hello@qlutch.test>"
SITE_URL = "https://qlutch.test"
