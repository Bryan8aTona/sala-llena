"""Settings comunes a todos los entornos. Cada entorno define DEBUG, SECRET_KEY y DATABASES."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "sala_llena",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
            ],
        },
    },
]

# Las fechas se guardan en UTC y se muestran en hora de la Ciudad de México (RNF-9).
LANGUAGE_CODE = "es-mx"
TIME_ZONE = "America/Mexico_City"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "sala_llena.Cuenta"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Sesión de Django con CSRF (ADR 0007). Por defecto toda vista exige sesión;
# las vistas públicas lo relajan de forma explícita.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["sala_llena.api.autenticacion.AutenticacionSesion"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # La SPA solo manda JSON: sin formularios HTML ni multipart.
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "sala_llena.api.errores.manejar_error",
    # Límite de intentos de inicio de sesión, por IP (ver `api/limites.py`).
    "DEFAULT_THROTTLE_RATES": {"sesion_minuto": "5/min", "sesion_hora": "20/hour"},
}

# La sesión dura 30 días y se renueva con cada petición: no vence a media entrada del evento.
SESSION_COOKIE_AGE = 30 * 24 * 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
# `CSRF_COOKIE_HTTPONLY` queda en False: la SPA lee el token para mandarlo en `X-CSRFToken`.

# Riesgo aceptado (spec 0001): la caché del límite de intentos vive en la memoria de cada
# proceso. Con varios workers de gunicorn el límite real se multiplica por su número y se
# reinicia al redesplegar. Sin `NUM_PROXIES`, DRF toma la IP de `X-Forwarded-For` completo;
# se fija en #23 contra la topología real de Render.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Contrato OpenAPI del que salen los tipos del frontend (ADR 0011).
SPECTACULAR_SETTINGS = {
    "TITLE": "Sala llena",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}
