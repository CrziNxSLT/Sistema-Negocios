from django.core.management import call_command
from django.test import TestCase

from HOME.models import Estados, Metodos_Pago, Tipo_Evento, Tipos_Estados, Tipos_Movimientos


class InitialReferencesCommandTests(TestCase):
    def test_command_is_idempotent(self):
        call_command("cargar_referencias", verbosity=0)
        counts = (
            Tipos_Estados.objects.count(),
            Estados.objects.count(),
            Tipo_Evento.objects.count(),
            Tipos_Movimientos.objects.count(),
            Metodos_Pago.objects.count(),
        )

        call_command("cargar_referencias", verbosity=0)

        self.assertEqual(
            (
                Tipos_Estados.objects.count(),
                Estados.objects.count(),
                Tipo_Evento.objects.count(),
                Tipos_Movimientos.objects.count(),
                Metodos_Pago.objects.count(),
            ),
            counts,
        )
