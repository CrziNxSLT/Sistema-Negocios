from django.core.management.base import BaseCommand
from django.db import transaction

from HOME.models import Estados, Metodos_Pago, Tipo_Evento, Tipos_Estados, Tipos_Movimientos


ESTADOS = {
    "GENERAL": ("ACTIVO", "ACTIVA", "INACTIVO"),
    "CAJA": ("ABIERTO", "CERRADO"),
    "VENTA": ("COMPLETADA", "ANULADA"),
    "COMPRA": ("PENDIENTE", "RECIBIDA"),
    "FIDELIZACION": ("DISPONIBLE", "CANJEADO"),
}

EVENTOS = (
    "APERTURA",
    "CIERRE",
    "INGRESO_VENTA",
    "TRANSFERENCIA_A_FONDO",
    "RETIRO_EFECTIVO",
    "TRANSFERENCIA_DESDE_FONDO",
    "ANULACION_VENTA_EGRESO",
    "ANULACION_VENTA_INGRESO",
)

MOVIMIENTOS = (
    "VENTA",
    "MOV_STOCK_ENTRADA",
    "MOV_STOCK_SALIDA",
    "MOV_STOCK_AJUSTE",
    "COMPRA A PROVEEDOR",
    "CANJE_CUPON",
    "AJUSTE_MANUAL",
    "ACUMULACION_COMPRA",
    "ANULACION_VENTA",
)


class Command(BaseCommand):
    help = "Crea los estados y catálogos de referencia que requiere el sistema."

    @transaction.atomic
    def handle(self, *args, **options):
        for tipo_nombre, nombres in ESTADOS.items():
            tipo, _ = Tipos_Estados.objects.get_or_create(nombre_tipo_estado=tipo_nombre)
            for nombre in nombres:
                if not Estados.objects.filter(nombre_estado=nombre).exists():
                    Estados.objects.create(nombre_estado=nombre, tipo_estado=tipo)

        for nombre in EVENTOS:
            if not Tipo_Evento.objects.filter(nombre_evento=nombre).exists():
                Tipo_Evento.objects.create(nombre_evento=nombre)

        for nombre in MOVIMIENTOS:
            if not Tipos_Movimientos.objects.filter(nombre_movimiento=nombre).exists():
                Tipos_Movimientos.objects.create(nombre_movimiento=nombre)

        if not Metodos_Pago.objects.filter(nombre_metodo="EFECTIVO").exists():
            Metodos_Pago.objects.create(nombre_metodo="EFECTIVO")

        self.stdout.write(self.style.SUCCESS("Referencias iniciales listas."))
