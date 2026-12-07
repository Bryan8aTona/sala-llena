"""Desarrollo local con la base de `docker compose`."""

import dj_database_url

from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "solo-para-desarrollo-local"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "web"]
# El proxy de Vite (5173) reenvía `Origin` hacia Django; en producción comparten origen (ADR 0001).
CSRF_TRUSTED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

DATABASES = {
    "default": dj_database_url.config(
        default="postgres://sala_llena:sala_llena@localhost:5432/sala_llena",
    ),
}
