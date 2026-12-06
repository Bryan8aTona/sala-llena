"""Prueba trivial: el proyecto arranca y la base de pruebas responde."""

import pytest
from django.db import connection


@pytest.mark.django_db
def test_la_base_de_pruebas_responde() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        assert cursor.fetchone() == (1,)
    assert connection.settings_dict["NAME"].startswith("test_")
