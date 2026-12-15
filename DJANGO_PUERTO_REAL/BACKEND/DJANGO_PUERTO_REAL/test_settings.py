"""Configuración aislada para pruebas, sin acceso a MySQL."""
import os

os.environ.setdefault('SECRET_KEY', 'test-only-key-never-use-in-production')
os.environ['DEBUG'] = 'true'
from .settings import *  # noqa: F403

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
ALLOWED_HOSTS = ['testserver', 'localhost', '127.0.0.1']
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
