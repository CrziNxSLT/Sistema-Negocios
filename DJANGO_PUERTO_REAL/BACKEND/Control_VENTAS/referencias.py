from HOME.models import Estados, Metodos_Pago, Tipo_Evento, Tipos_Estados, Tipos_Movimientos


def preparar_referencias():
    for tipo, nombre in [('CAJA', 'ABIERTO'), ('CAJA', 'CERRADO'), ('VENTA', 'COMPLETADA')]:
        tipo_estado, _ = Tipos_Estados.objects.get_or_create(nombre_tipo_estado=tipo)
        Estados.objects.get_or_create(nombre_estado=nombre, defaults={'tipo_estado': tipo_estado})
    for nombre in ('APERTURA', 'CIERRE', 'INGRESO_VENTA'):
        Tipo_Evento.objects.get_or_create(nombre_evento=nombre)
    for nombre in ('VENTA', 'MOV_STOCK_AJUSTE'):
        Tipos_Movimientos.objects.get_or_create(nombre_movimiento=nombre)
    Metodos_Pago.objects.get_or_create(nombre_metodo='EFECTIVO')

