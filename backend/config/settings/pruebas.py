"""Pruebas en local y en la CI. `conftest.py` aborta si la base no es local y de pruebas (RNF-1).

Lee `DATABASE_URL_PRUEBAS`, nunca `DATABASE_URL`, para que una credencial real en el entorno
no llegue a las pruebas ni por descuido.
"""

import os

import dj_database_url

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = "solo-para-pruebas"
ALLOWED_HOSTS = ["testserver"]

_base = dj_database_url.parse(
    os.environ.get(
        "DATABASE_URL_PRUEBAS",
        "postgres://sala_llena:sala_llena@localhost:5432/test_sala_llena",
    ),
)
# La base ya se llama test_…; sin esto Django crearía test_test_….
_base["TEST"] = {"NAME": _base["NAME"]}
DATABASES = {"default": _base}

# Acelera las pruebas que crean cuentas; nunca se usa fuera de ellas.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
