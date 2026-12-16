"""Entorno SQLite aislado para probar el POS localmente."""
from .test_settings import *  # noqa: F403

DEBUG = True
DEMO_POS_ENABLED = True
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'demo.sqlite3'}}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.PBKDF2PasswordHasher']

