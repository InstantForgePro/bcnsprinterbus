# bcnsprinterbus/settings.py
from pathlib import Path
import os

# === Paths & base ===
BASE_DIR = Path(__file__).resolve().parent.parent

# === Core ===
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
DEBUG = os.getenv("DEBUG", "1") == "1"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost,bcnsprinterbus.com").split(",")

# Sugeridos para dev/proxy/túneles
CSRF_TRUSTED_ORIGINS = [
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "https://bcnsprinterbus.com",
    "https://www.bcnsprinterbus.com",
    "https://*.ngrok-free.app",
]

# === Apps ===
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "api",
]

# === Middleware ===
# corsheaders debe ir antes de CommonMiddleware
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "bcnsprinterbus.urls"
WSGI_APPLICATION = "bcnsprinterbus.wsgi.application"

# === Templates (corrige admin.E402/E404/W411) ===
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],   # index.html aquí
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",   # necesario para el sidebar del admin
                "django.contrib.auth.context_processors.auth",  # auth en templates/admin
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "django.template.context_processors.static",
                "django.template.context_processors.tz",
            ],
        },
    },
]

# === Database (SQLite por defecto) ===
DATABASES = {
    "default": {
        "ENGINE": os.getenv("DB_ENGINE", "django.db.backends.sqlite3"),
        "NAME": os.getenv("DB_NAME", BASE_DIR / "db.sqlite3"),
        # Para Postgres en prod, define:
        # DB_ENGINE=django.db.backends.postgresql
        # DB_NAME=bcnsprinterbus  DB_USER=...  DB_PASSWORD=...  DB_HOST=...  DB_PORT=5432
    }
}

# === i18n / TZ ===
LANGUAGE_CODE = "es-es"
TIME_ZONE = "Europe/Madrid"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# === Static files ===
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]  # para assets en desarrollo
STATIC_ROOT = BASE_DIR / "staticfiles"    # destino de collectstatic en producción

# === CORS (abierto en dev) ===
CORS_ALLOW_ALL_ORIGINS = True

# === Stripe ===
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "sk_test_xxx")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "whsec_xxx")
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8000")

# === Google Maps (úsalo en urls.py con extra_context o un context processor propio) ===
GMAPS_API_KEY = os.getenv("GMAPS_API_KEY", "")

# === Email (SMTP por defecto; ajusta tus credenciales) ===
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.sendgrid.net")
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "apikey")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "SG.xxxxx")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"

DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "BCN Sprinter <bookings@bcnsprinterbus.com>")
BOOKINGS_TO_EMAIL = os.getenv("BOOKINGS_TO_EMAIL", "reservas@bcnsprinterbus.com")

# Si prefieres no enviar correos en local, pon:
# EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

# === Logging básico a consola ===
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

# === Seguridad (ajusta en producción) ===
SECURE_BROWSER_XSS_FILTER = True
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "0") == "1"
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", "0") == "1"
