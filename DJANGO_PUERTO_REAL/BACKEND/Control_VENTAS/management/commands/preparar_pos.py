from django.core.management.base import BaseCommand
from django.db import transaction
from Control_VENTAS.referencias import preparar_referencias


class Command(BaseCommand):
    help = 'Crea los datos de referencia que necesita el punto de venta.'

    @transaction.atomic
    def handle(self, *args, **options):
        preparar_referencias()
        self.stdout.write('Referencias del punto de venta preparadas.')
