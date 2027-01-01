from .base import *  # noqa: F403
from .base import MIDDLEWARE, env

DEBUG = True
SECRET_KEY = env("DJANGO_SECRET_KEY", default="dev-only-insecure-key-do-not-use-in-prod")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", ".localhost"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# The app's web preview (`npm run web` in mobile/) runs on another port.
MIDDLEWARE = ["core.dev.allow_app_preview", *MIDDLEWARE]
LANDING_URL = env("LANDING_URL", default="http://localhost:3100")
