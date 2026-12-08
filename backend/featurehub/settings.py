"""Configuração do FeatureHub (monólito modular — ver SCRUM-61)."""

import os
from pathlib import Path

import dj_database_url

from featurehub.env import require_env

BASE_DIR = Path(__file__).resolve().parent.parent

DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"

# Em desenvolvimento há um valor de recurso; fora de DEBUG a chave é obrigatória.
SECRET_KEY = (
    os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key")
    if DEBUG
    else require_env("DJANGO_SECRET_KEY")
)

ALLOWED_HOSTS = [
    h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    # Módulos do FeatureHub (um app por módulo da arquitetura)
    "apps.core",
    "apps.requests",
    "apps.prioritization",
    "apps.backlog",
    "apps.roadmap",
    "apps.requirements",
    "apps.collaboration",
    "apps.analytics",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "featurehub.urls"
WSGI_APPLICATION = "featurehub.wsgi.application"

DATABASES = {"default": dj_database_url.parse(require_env("DATABASE_URL"), conn_max_age=60)}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "pt-pt"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Sessão por cookies e CSRF nas escritas (SCRUM-61, NFR-07/08)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# HTTPS em produção (check --deploy, SCRUM-96). Em DEBUG fica desligado; fora dele
# liga-se por omissão e cada valor pode mudar por variável de ambiente.
SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SECURE_SSL_REDIRECT", "0" if DEBUG else "1") == "1"
SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "0" if DEBUG else "3600"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
# Sem HSTS preload: inscreve o domínio na lista dos browsers e é difícil de desfazer.
SILENCED_SYSTEM_CHECKS = ["security.W021"]
if os.environ.get("DJANGO_BEHIND_HTTPS_PROXY") == "1":
    # O HTTPS termina num proxy à frente da API, que indica o protocolo original neste cabeçalho.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "apps.core.permissions.IsMember",
    ],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"featurehub": {"handlers": ["console"], "level": "INFO"}},
}

# IA (Claude). Sem chave, a aplicação usa as regras locais e continua a funcionar.
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")
