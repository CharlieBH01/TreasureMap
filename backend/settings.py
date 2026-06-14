"""Django settings for the TreasureMap facade-configurator API.

Deliberately minimal: this backend serves JSON only (no admin, sessions or
templates yet). The domain logic lives in the framework-agnostic
`configurator/` package; this project is a thin HTTP layer over it.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Development-only key — replace via environment variable before any deployment
SECRET_KEY = "django-insecure-treasuremap-dev-key-change-before-deploy"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "configurator_api",
    "frontend",
]

# NOTE: CsrfViewMiddleware is intentionally absent — the frontend's fetch()
# POSTs send no CSRF token. Adding it later requires updating the JS in
# frontend/static/frontend/js/api.js to pass the token.
MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "backend.urls"
WSGI_APPLICATION = "backend.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

STATIC_URL = "static/"

# No models yet, but Django requires a database config to boot
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "UTC"
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
