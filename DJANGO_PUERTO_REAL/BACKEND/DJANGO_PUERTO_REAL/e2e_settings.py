"""Configuración exclusiva para pruebas de navegador."""
import os
from pathlib import Path
from .test_settings import *  # noqa: F403

E2E_ENABLED = True
database_path = os.environ.get('E2E_DB_PATH')
if not database_path or not Path(database_path).is_absolute():
    raise RuntimeError('E2E_DB_PATH debe ser una ruta absoluta de prueba.')
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': database_path}}
