from .base import *  # noqa: F403
from .base import env

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY")  # required: fails loudly if missing
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

# On Vercel the landing project owns the public domain and forwards Django's paths to this
# project, so the visitor's host arrives in X-Forwarded-Host. Vercel's own hostnames for this
# deployment are allowed too, so health checks and previews work.
USE_X_FORWARDED_HOST = True
for _host in (env("VERCEL_URL", default=""), env("VERCEL_PROJECT_PRODUCTION_URL", default="")):
    if _host and _host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_host)

# On Vercel, collectstatic's output (including the manifest that hashed names come from) goes
# to the CDN, not into the function, so the manifest storage can't look names up at runtime.
# Serve plain names there; the build still collects every file.
if env("VERCEL", default=""):
    STORAGES = {
        **STORAGES,  # noqa: F405
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

SITE_URL = env("SITE_URL", default="https://qlutchsportsandevents.in")

# Serverless: each request may land on a fresh instance, so don't hold connections open.
# Use Neon's pooled connection string (host contains "-pooler") for DATABASE_URL.
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=0)  # noqa: F405

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_HSTS_SECONDS", default=60 * 60 * 24 * 30)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
        "mail": {"class": "core.error_mail.MailErrors"},
    },
    "loggers": {"django.request": {"handlers": ["mail"]}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
