"""Todo cambio de modelos viene con su migración."""

import pytest
from django.core.management import call_command


@pytest.mark.django_db
def test_no_faltan_migraciones() -> None:
    call_command("makemigrations", "--check", "--dry-run", verbosity=0)
