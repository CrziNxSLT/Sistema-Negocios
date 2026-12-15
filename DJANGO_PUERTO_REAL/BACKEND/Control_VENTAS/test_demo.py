from io import StringIO
from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings


class DatosDemoTests(TestCase):
    def test_requiere_configuracion_aislada(self):
        with override_settings(DEMO_POS_ENABLED=False):
            with self.assertRaises(CommandError):
                call_command('seed_pos_demo')

    @override_settings(DEMO_POS_ENABLED=True)
    def test_crea_cuentas_y_no_sobrescribe_claves(self):
        salida = StringIO()
        call_command('seed_pos_demo', stdout=salida)
        User = get_user_model()
        jefe = User.objects.get(username='demo_jefe')
        self.assertEqual(jefe.perfil.rol, 'JEFE')
        self.assertTrue(hasattr(jefe, 'empleado'))
        clave = jefe.password
        with self.assertRaises(CommandError):
            call_command('seed_pos_demo', stdout=StringIO())
        jefe.refresh_from_db()
        self.assertEqual(jefe.password, clave)
