from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from autenticacion.models import Perfil


class Command(BaseCommand):
    help = 'Crea cuentas ficticias exclusivamente en la base aislada de E2E.'

    def handle(self, *args, **options):
        if not getattr(settings, 'E2E_ENABLED', False):
            raise CommandError('Usa la configuración e2e_settings.')
        for role in ('JEFE', 'EMPLEADO', 'CLIENTE'):
            user, _ = get_user_model().objects.get_or_create(username=f'e2e_{role.lower()}')
            user.set_password('e2e-test-password')
            user.save()
            Perfil.objects.filter(usuario=user).update(rol=role)
