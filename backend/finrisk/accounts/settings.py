"""Dedicated account schema. No fallback to private workspace identities."""

import os

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

SECRET_KEY = os.environ["FINRISK_ACCOUNT_SECRET"]
if len(SECRET_KEY) < 40:
    raise ImproperlyConfigured("Account signing key missing")
DATABASES = {
    "default": dj_database_url.parse(
        os.getenv("FINRISK_ACCOUNTS_DATABASE_URL") or os.environ["DATABASE_URL"],
        conn_max_age=0,
    )
}
db = DATABASES["default"]
if not db["ENGINE"].endswith("postgresql"):
    raise ImproperlyConfigured("PostgreSQL required")
db.setdefault("OPTIONS", {}).update(
    options="-c search_path=finrisk_v06", connect_timeout=5, prepare_threshold=None
)
if os.getenv("VERCEL"):
    db["OPTIONS"]["sslmode"] = "require"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "finrisk.accounts",
]
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_AGE = 86400
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + k}
    for k in (
        "UserAttributeSimilarityValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
] + [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    }
]
