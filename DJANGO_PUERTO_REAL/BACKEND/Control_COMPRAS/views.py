from autenticacion.permissions import manager_required
from rest_framework import viewsets, status
from autenticacion.permissions import IsManager
from django.db import transaction
from rest_framework.response import Response
from rest_framework.decorators import action
from django.http import HttpResponse
from django.template.loader import get_template
from django.utils import timezone
from xhtml2pdf import pisa
from io import BytesIO

from django.views.generic import TemplateView
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator

from django.db.models import Max
from HOME.models import Compras, Proveedores, Productos, Stocks, Historial_Stock, Tipos_Movimientos, Estados
from .serializers import CompraSerializer, ProveedorSerializer
from Auditoria.services import crear_registro

# --- Vistas de Template ---
@method_decorator(manager_required, name='dispatch')
class ProveedorListView(TemplateView):
    template_name = 'HOME/Proveedores.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['page_title'] = "Gestión de Proveedores"
        context['proveedores'] = Proveedores.objects.all()
        return context


# --- Vistas de API ---
class CompraViewSet(viewsets.ModelViewSet):
    permission_classes = [IsManager]
    queryset = Compras.objects.all()
    serializer_class = CompraSerializer

    def get_serializer_context(self):
        """
        Contexto extra proporcionado a la clase serializadora.
        """
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        instance = Compras.objects.select_for_update().select_related(
            'estado_compra', 'proveedor_compra'
        ).get(pk=instance.pk)
        serializer = self.get_serializer(instance, data=request.data, partial=kwargs.pop('partial', False))
        serializer.is_valid(raise_exception=True)

        # Comprueba si solo se está cambiando el estado
        data_keys = list(request.data.keys())
        is_status_change_only = 'estado_compra' in data_keys and len(data_keys) == 1

        if not is_status_change_only:
            # Aplica la regla de 20 minutos para todas las demás ediciones
            time_diff = timezone.now() - instance.fecha_compra
            if time_diff.total_seconds() > 1200: # 20 minutos
                return Response(
                    {"error": "Solo se puede editar la compra dentro de los 20 minutos de su creacion."},
                    status=status.HTTP_403_FORBIDDEN
                )

        nuevo_estado = serializer.validated_data.get('estado_compra', instance.estado_compra)
        
        try:
            estado_recibida = Estados.objects.get(nombre_estado='RECIBIDA')
        except Estados.DoesNotExist:
            return Response({"error": "Estado 'RECIBIDA' no encontrado."}, status=status.HTTP_400_BAD_REQUEST)

        ya_recibida = instance.estado_compra == estado_recibida
        if ya_recibida and nuevo_estado != estado_recibida:
            return Response(
                {"error": "No se puede volver una compra recibida a pendiente sin revertir su inventario."},
                status=status.HTTP_409_CONFLICT,
            )

        if ya_recibida and any(key != 'estado_compra' for key in request.data.keys()):
            return Response(
                {"error": "Una compra recibida no permite editar proveedor, detalles ni pagos."},
                status=status.HTTP_409_CONFLICT,
            )

        recibe_compra = nuevo_estado == estado_recibida and not ya_recibida
        if recibe_compra and set(request.data.keys()) != {'estado_compra'}:
            return Response(
                {"error": "Guarda los cambios de la compra pendiente antes de marcarla como recibida."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if recibe_compra:
            try:
                tipo_movimiento = Tipos_Movimientos.objects.get(nombre_movimiento='COMPRA A PROVEEDOR')
                
                empleado = None
                if hasattr(request.user, 'empleado'):
                    empleado = request.user.empleado
                else:
                    return Response({"error": "Solo los empleados pueden realizar esta acción."}, status=status.HTTP_403_FORBIDDEN)

                # Guardar el estado recibido y registrar el stock dentro de la misma transacción.
                self.perform_update(serializer)

                cantidades_por_producto = {}
                for detalle in instance.detalles.select_related('producto_dt_comp').all():
                    cantidades_por_producto[detalle.producto_dt_comp_id] = (
                        cantidades_por_producto.get(detalle.producto_dt_comp_id, 0)
                        + detalle.cant_det_comp
                    )

                for producto_id, cantidad in sorted(cantidades_por_producto.items()):
                    producto = Productos.objects.select_for_update().get(pk=producto_id)
                    ultimo_lote = Stocks.objects.filter(
                        producto_en_stock=producto
                    ).aggregate(ultimo=Max('lote_stock'))['ultimo']
                    numero_lote = (ultimo_lote if ultimo_lote is not None else 0) + 1
                    stock = Stocks.objects.create(
                        producto_en_stock=producto,
                        cantidad_actual_stock=cantidad,
                        lote_stock=numero_lote,
                        observaciones_stock=f"Ingreso por compra #{instance.id_compra}",
                    )

                    Historial_Stock.objects.create(
                        stock_hs=stock,
                        cantidad_hstock=str(cantidad),
                        stock_anterior_hstock=0,
                        stock_nuevo_hstock=cantidad,
                        tipo_movimiento_hs=tipo_movimiento,
                        empleado_hs=empleado,
                        observaciones_hstock=f"Entrada por compra ID: {instance.id_compra}",
                    )
                
                # --- REGISTRO DE AUDITORÍA ---
                crear_registro(
                    usuario=request.user,
                    accion='COMPRA_RECIBIDA',
                    detalles={
                        'compra_id': instance.id_compra,
                        'proveedor': instance.proveedor_compra.nombre_proveedor if instance.proveedor_compra else None,
                        'total_compra': str(instance.total_compra)
                    }
                )
                # --- FIN REGISTRO ---

            except Tipos_Movimientos.DoesNotExist:
                return Response({"error": "Tipo de movimiento 'COMPRA A PROVEEDOR' no encontrado."}, status=status.HTTP_400_BAD_REQUEST)
            except Exception:
                raise

        else:
            self.perform_update(serializer)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def generate_pdf(self, request, pk=None):
        compra = self.get_object()
        template = get_template('Control_COMPRAS/compra_pdf.html')
        context = {'compra': compra}
        html = template.render(context)
        
        result = BytesIO()
        pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
        
        if not pdf.err:
            response = HttpResponse(result.getvalue(), content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename=compra_{compra.id_compra}.pdf'
            return response
        return Response({'error': 'Error al generar el PDF'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ProveedorViewSet(viewsets.ModelViewSet):
    permission_classes = [IsManager]
    queryset = Proveedores.objects.all()
    serializer_class = ProveedorSerializer
