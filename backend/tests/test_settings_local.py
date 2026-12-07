"""RN de sesión (ADR 0007): en desarrollo el proxy de Vite reenvía `Origin: http://localhost:5173`
hacia Django; sin confiar en ese origen, todo POST con CSRF falla con 403."""

import importlib


def test_local_confia_en_el_origen_de_vite() -> None:
    local = importlib.import_module("config.settings.local")
    assert "http://localhost:5173" in local.CSRF_TRUSTED_ORIGINS
    assert "http://127.0.0.1:5173" in local.CSRF_TRUSTED_ORIGINS


def test_la_base_no_confia_en_origenes_de_desarrollo() -> None:
    base = importlib.import_module("config.settings.base")
    assert not getattr(base, "CSRF_TRUSTED_ORIGINS", [])


def test_local_acepta_el_host_que_manda_el_proxy_en_docker() -> None:
    # En `docker compose`, Vite reescribe `Host` al destino (`web:8000`); la prueba de humo
    # corre fuera de Docker y no lo cubre.
    local = importlib.import_module("config.settings.local")
    assert "web" in local.ALLOWED_HOSTS
