"""Configuración para un servidor de pruebas detrás de Caddy y nginx."""
from .settings import *  # noqa: F403
from .settings import env_bool
import os
from django.core.exceptions import ImproperlyConfigured

if DEBUG or len(SECRET_KEY) < 50 or 'cambia' in SECRET_KEY.lower():  # noqa: F405
    raise ImproperlyConfigured('Configura DEBUG=false y una SECRET_KEY aleatoria de al menos 50 caracteres.')
if not os.getenv('DB_NAME', '').endswith('_staging'):
    raise ImproperlyConfigured('La base de pruebas debe terminar en _staging.')
if not ALLOWED_HOSTS or not CSRF_TRUSTED_ORIGINS:  # noqa: F405
    raise ImproperlyConfigured('Configura el dominio y los orígenes HTTPS de staging.')

SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SECURE_SSL_REDIRECT = True
DEMO_POS_ENABLED = env_bool('STAGING_SEED_ENABLED', False)
