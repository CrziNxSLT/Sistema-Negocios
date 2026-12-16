from autenticacion.permissions import operational_required
from rest_framework import viewsets, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.decorators import action
from django.http import HttpResponse
from django.template.loader import get_template
from django.utils import timezone
from xhtml2pdf import pisa
from io import BytesIO
from django.db import transaction
from django.db.models import Sum
from autenticacion.permissions import IsOperationalUser
from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from HOME.models import (
    Ventas, Stocks, Historial_Stock,
    Cajas, Historial_Caja, Tipos_Movimientos, Tipo_Evento, Productos,
    Promos_Clientes, Estados, Historial_Puntos, Clientes, Empleados,
    Transacciones_Puntos,
)
from .serializers import VentaSerializer
from Auditoria.services import crear_registro

# En Control_VENTAS/views.py

from django.views.generic import TemplateView

@method_decorator(operational_required, name='dispatch')
class VentaView(TemplateView):
    template_name = "Control_VENTAS/Venta.html"

# --- Vista de Template para el Dashboard de Ventas ---
@method_decorator(operational_required, name='dispatch')
class VentasDashboardView(TemplateView):
    template_name = 'ventas_dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = "Punto de Venta (POS)"
        context['productos'] = Productos.objects.filter(DELETE_Prod=False)
        context['clientes'] = Clientes.objects.all()
        return context


# --- Vistas de API ---
class VentaViewSet(viewsets.ModelViewSet):
    permission_classes = [IsOperationalUser]
    http_method_names = ['get', 'post', 'put', 'patch', 'head', 'options']
    queryset = Ventas.objects.all()
    serializer_class = VentaSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context

    def perform_create(self, serializer):
        empleado = getattr(self.request.user, 'empleado', None)
        if empleado is None:
            raise PermissionDenied("El usuario no tiene un perfil de empleado.")

        caja = serializer.validated_data.get('caja_venta')
        if (
            caja is None
            or caja.DELETE_Caja
            or caja.estado_caja.nombre_estado != 'ABIERTO'
        ):
            raise ValidationError({"caja_venta": "Selecciona una caja abierta y activa."})

        try:
            estado_completada = Estados.objects.get(nombre_estado='COMPLETADA')
        except Estados.DoesNotExist as error:
            raise ValidationError("Falta cargar el estado de venta COMPLETADA.") from error

        serializer.save(empleado_venta=empleado, estado_venta=estado_completada)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        
        empleado = None
        if hasattr(request.user, 'empleado'):
            empleado = request.user.empleado
        else:
            return Response({"error": "Solo los empleados pueden realizar esta acción."},
                            status=status.HTTP_403_FORBIDDEN)

        with transaction.atomic():
            instance = Ventas.objects.select_for_update().select_related(
                'estado_venta', 'caja_venta', 'cliente_venta', 'promo_aplicada'
            ).get(pk=instance.pk)
            # Comprobar solicitud de anulación
            nuevo_estado_id = request.data.get('estado_venta')
            
            try:
                estado_anulada = Estados.objects.get(nombre_estado='ANULADA')
            except Estados.DoesNotExist:
                return Response({"error": "Estado 'ANULADA' no encontrado."}, status=status.HTTP_400_BAD_REQUEST)

            try:
                solicita_anulacion = (
                    nuevo_estado_id is not None
                    and int(nuevo_estado_id) == estado_anulada.id_estado
                )
            except (TypeError, ValueError):
                return Response(
                    {"error": "El estado de venta enviado no es válido."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if solicita_anulacion and instance.estado_venta != estado_anulada:
                # Comprobar límite de 20 minutos para anulación
                time_diff = timezone.now() - instance.fecha_venta
                if time_diff.total_seconds() > 1200: # 20 minutos
                    return Response(
                        {"error": "La venta solo puede ser anulada dentro de los 20 minutos de su creacion."},
                        status=status.HTTP_403_FORBIDDEN
                    )

                # --- REGISTRO DE AUDITORÍA ---
                crear_registro(
                    usuario=request.user,
                    accion='ANULACION_VENTA',
                    detalles={
                        'venta_id': instance.id_venta,
                        'cliente': instance.cliente_venta.id_cliente if instance.cliente_venta else None,
                        'total_original': str(instance.total_venta),
                        'realizada_por': instance.empleado_venta.user_empleado.username if instance.empleado_venta else None
                    }
                )
                # --- FIN REGISTRO ---
                
                # Revertir Stock
                try:
                    tipo_movimiento_entrada = Tipos_Movimientos.objects.get(nombre_movimiento='MOV_STOCK_ENTRADA')
                except Tipos_Movimientos.DoesNotExist:
                    return Response({"error": "Tipo de movimiento 'MOV_STOCK_ENTRADA' no encontrado."}, status=status.HTTP_400_BAD_REQUEST)

                salidas_stock = list(
                    Historial_Stock.objects.select_for_update()
                    .filter(
                        observaciones_hstock=f"Salida por venta ID: {instance.id_venta}",
                        tipo_movimiento_hs__nombre_movimiento='VENTA',
                        DELETE_Hstock=False,
                    )
                    .order_by('id_historial_stock')
                )
                if not salidas_stock:
                    return Response(
                        {"error": "No se encontraron movimientos de stock para revertir esta venta."},
                        status=status.HTTP_409_CONFLICT,
                    )

                for salida in salidas_stock:
                    stock = Stocks.objects.select_for_update().get(pk=salida.stock_hs_id)
                    cantidad_restaurada = abs(int(salida.cantidad_hstock))
                    stock_anterior = stock.cantidad_actual_stock
                    stock.cantidad_actual_stock += cantidad_restaurada
                    stock.save(update_fields=['cantidad_actual_stock'])

                    Historial_Stock.objects.create(
                        stock_hs=stock,
                        cantidad_hstock=str(cantidad_restaurada),
                        stock_anterior_hstock=stock_anterior,
                        stock_nuevo_hstock=stock.cantidad_actual_stock,
                        tipo_movimiento_hs=tipo_movimiento_entrada,
                        empleado_hs=empleado,
                        observaciones_hstock=f"Entrada por anulacion de venta ID: {instance.id_venta}",
                    )
                
                # Revertir Caja
                caja = Cajas.objects.select_for_update().get(pk=instance.caja_venta_id)
                
                # Revertir ingreso de la venta
                monto_ingreso_original = instance.total_venta
                saldo_anterior_caja = caja.monto_teorico_caja
                caja.monto_teorico_caja -= monto_ingreso_original
                caja.save()

                tipo_evento_egreso_anulacion, _ = Tipo_Evento.objects.get_or_create(nombre_evento="ANULACION_VENTA_EGRESO")
                Historial_Caja.objects.create(
                    caja_hc=caja,
                    empleado_hc=empleado,
                    tipo_event_caja=tipo_evento_egreso_anulacion,
                    cantidad_movida_hcaja=monto_ingreso_original * -1, # Negativo para egreso
                    saldo_anterior_hcaja=saldo_anterior_caja,
                    nuevo_saldo_hcaja=caja.monto_teorico_caja,
                    descripcion_hcaja=f"Egreso por anulacion de ingreso de venta ID: {instance.id_venta}"
                )

                # Revertir egreso por vuelto entregado (si lo hubo)
                if hasattr(instance, 'vuelto_entregado') and instance.vuelto_entregado > 0:
                    saldo_anterior_vuelto = caja.monto_teorico_caja
                    caja.monto_teorico_caja += instance.vuelto_entregado
                    caja.save()

                    tipo_evento_ingreso_anulacion, _ = Tipo_Evento.objects.get_or_create(nombre_evento="ANULACION_VENTA_INGRESO")
                    Historial_Caja.objects.create(
                        caja_hc=caja,
                        empleado_hc=empleado,
                        tipo_event_caja=tipo_evento_ingreso_anulacion,
                        cantidad_movida_hcaja=instance.vuelto_entregado,
                        saldo_anterior_hcaja=saldo_anterior_vuelto,
                        nuevo_saldo_hcaja=caja.monto_teorico_caja,
                        descripcion_hcaja=f"Ingreso por anulacion de vuelto de venta ID: {instance.id_venta}"
                    )
                
                # Revertir solo los puntos efectivamente acreditados por el QR.
                if instance.cliente_venta and instance.puntos_cargados_qr:
                    cliente = Clientes.objects.select_for_update().get(pk=instance.cliente_venta_id)
                    descripcion = f"Puntos por venta #{instance.id_venta}"
                    puntos_acreditados = Transacciones_Puntos.objects.filter(
                        cliente_trans_puntos=cliente,
                        descripcion_trans_puntos=descripcion,
                        puntos_transaccion__gt=0,
                        DELETE_Trans_Puntos=False,
                    ).aggregate(total=Sum('puntos_transaccion'))['total'] or 0

                    if puntos_acreditados > 0:
                        puntos_anteriores = Transacciones_Puntos.objects.filter(
                            cliente_trans_puntos=cliente,
                            DELETE_Trans_Puntos=False,
                        ).aggregate(total=Sum('puntos_transaccion'))['total'] or 0
                        tipo_movimiento_anulacion, _ = Tipos_Movimientos.objects.get_or_create(
                            nombre_movimiento='ANULACION_VENTA'
                        )
                        transaccion = Transacciones_Puntos.objects.create(
                            cliente_trans_puntos=cliente,
                            puntos_transaccion=-puntos_acreditados,
                            descripcion_trans_puntos=f"Anulación de venta #{instance.id_venta}",
                        )
                        Historial_Puntos.objects.create(
                            trans_hist_puntos=transaccion,
                            puntos_movidos=-puntos_acreditados,
                            puntos_anteriores=puntos_anteriores,
                            puntos_nuevos=puntos_anteriores - puntos_acreditados,
                            tipo_mov_hist_puntos=tipo_movimiento_anulacion,
                        )
                
                # Revertir estado del cupón (si se aplicó uno)
                if instance.promo_aplicada:
                    try:
                        estado_disponible = Estados.objects.get(nombre_estado='DISPONIBLE')
                    except Estados.DoesNotExist:
                        from rest_framework.exceptions import ValidationError
                        raise ValidationError("Estado 'DISPONIBLE' no encontrado.")
                    instance.promo_aplicada.estado_promo_cli = estado_disponible
                    instance.promo_aplicada.save()

            # Proceder con la actualización (ej., cambiando el estado a ANULADA)
            return super().update(request, *args, **kwargs)

    @action(detail=True, methods=['get'])
    def generate_ticket_pdf(self, request, pk=None):
        venta = self.get_object()
        template = get_template('Control_VENTAS/venta_ticket.html')
        context = {'venta': venta}
        html = template.render(context)
        
        result = BytesIO()
        pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
        
        if not pdf.err:
            response = HttpResponse(result.getvalue(), content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename=ticket_venta_{venta.id_venta}.pdf'
            return response
        return Response({'error': 'Error al generar el PDF'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
