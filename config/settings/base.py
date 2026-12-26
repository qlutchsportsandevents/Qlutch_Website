"""Settings shared by every environment. Environment files override what they need."""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env", overwrite=False)

SECRET_KEY = env("DJANGO_SECRET_KEY", default="")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "whitenoise.runserver_nostatic",
    "django.contrib.staticfiles",
    "django_htmx",
    "django_tailwind_cli",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "rest_framework",
    "rest_framework_simplejwt",
    "core",
    "accounts",
    "organisers",
    "corporate",
    "teams",
    "tournaments",
    "matches",
    "stats",
    "api",
]

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "accounts:me"
LOGOUT_REDIRECT_URL = "core:home"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",  # staff and demo passwords
    "allauth.account.auth_backends.AuthenticationBackend",
]

# Players sign in with Google only (django-allauth). The email/password form on our own
# sign-in page is for staff and demo accounts; allauth's own local sign-up is switched off.
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", default="")
GOOGLE_CLIENT_SECRET = env("GOOGLE_CLIENT_SECRET", default="")
# Every client id whose Google ID tokens the JWT exchange accepts (web, Android, iOS).
GOOGLE_ID_TOKEN_AUDIENCES = env.list("GOOGLE_ID_TOKEN_AUDIENCES", default=[]) or (
    [GOOGLE_CLIENT_ID] if GOOGLE_CLIENT_ID else []
)
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*"]
ACCOUNT_EMAIL_VERIFICATION = "none"  # Google has verified it
ACCOUNT_ADAPTER = "accounts.adapters.AccountAdapter"
SOCIALACCOUNT_ADAPTER = "accounts.adapters.SocialAccountAdapter"
SOCIALACCOUNT_ONLY = True
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True  # a staff or demo account signs in with Google too
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
SOCIALACCOUNT_LOGIN_ON_GET = False  # the button POSTs, so a link can't sign anyone in
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APPS": [
            {"client_id": GOOGLE_CLIENT_ID, "secret": GOOGLE_CLIENT_SECRET, "key": ""},
        ],
        "SCOPE": ["profile", "email"],  # basic scopes: no Google verification review
        "AUTH_PARAMS": {"prompt": "select_account"},
    }
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        # First, so a phone whose token ran out hears 401, not 403.
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_THROTTLE_RATES": {
        "auth": "20/min",
        "quick_match": "60/hour",
        "sync": "240/min",
        "report": "10/hour",
    },
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    # A new one comes with every refresh, so only a phone unused this long is signed out.
    "REFRESH_TOKEN_LIFETIME": timedelta(days=90),
    "ROTATE_REFRESH_TOKENS": True,
    "UPDATE_LAST_LOGIN": True,
}

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "core.middleware.no_null_bytes",  # after CSRF, which reads forms first and handles bad ones
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_htmx.middleware.HtmxMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "api.middleware.app_version",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.site",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": env.db("DATABASE_URL", default="postgres://qlutch:qlutch@localhost:5433/qlutch"),
}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-in"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# django-tailwind-cli: source CSS lives in assets/css/source.css, output in static/css/tailwind.css
TAILWIND_CLI_SRC_CSS = "assets/css/source.css"
TAILWIND_CLI_DIST_CSS = "css/tailwind.css"
TAILWIND_CLI_VERSION = "4.3.5"  # pinned for reproducible builds

# The public landing page (the Next.js site in landing/). On Vercel it is served at "/" on
# the same domain; in development it runs on its own port.
LANDING_URL = env("LANDING_URL", default="/")
# The oldest app that may go online, by its versionCode. 0: any.
MIN_APP_BUILD = env.int("MIN_APP_BUILD", default=0)
# The WhatsApp number captains message (also in landing/content/site.ts): no + or spaces.
QLUTCH_WHATSAPP = env("QLUTCH_WHATSAPP", default="918939915512")

# Emails about entries (tournaments/alerts.py), sent from a Gmail account with an app password
# (Google Account > Security > App passwords). Nothing is sent until both are set.
QLUTCH_EMAIL = env("QLUTCH_EMAIL", default="").strip()
EMAIL_HOST = "smtp.gmail.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 6  # a captain may be waiting for the page
EMAIL_HOST_USER = QLUTCH_EMAIL
EMAIL_HOST_PASSWORD = env("QLUTCH_EMAIL_PASSWORD", default="").replace(" ", "")
DEFAULT_FROM_EMAIL = f"Qlutch <{QLUTCH_EMAIL}>"
SEND_ALERTS = bool(QLUTCH_EMAIL and EMAIL_HOST_PASSWORD)
# Who hears about a new team: comma-separated, the sending account itself if left out.
ALERT_EMAILS = env.list("QLUTCH_ALERT_EMAILS", default=[QLUTCH_EMAIL] if QLUTCH_EMAIL else [])
# Where links in emails point.
SITE_URL = env("SITE_URL", default="http://localhost:8010")
