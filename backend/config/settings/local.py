"""Desarrollo local con la base de `docker compose`."""

import dj_database_url

from .base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "solo-para-desarrollo-local"
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "web"]

DATABASES = {
    "default": dj_database_url.config(
        default="postgres://sala_llena:sala_llena@localhost:5432/sala_llena",
    ),
}
