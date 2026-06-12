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
    "configurator_api",
]

MIDDLEWARE = [
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "backend.urls"
WSGI_APPLICATION = "backend.wsgi.application"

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
