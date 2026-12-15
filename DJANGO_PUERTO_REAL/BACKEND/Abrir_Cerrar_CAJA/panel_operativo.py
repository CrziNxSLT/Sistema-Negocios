"""Apertura y cierre de caja desde la interfaz operativa."""
from decimal import Decimal
from django.db import transaction
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsOperationalUser
from Control_VENTAS.pos import caja_abierta, empleado_activo
from HOME.models import Cajas, Estados, Historial_Caja
from . import services


class Apertura(serializers.Serializer):
    monto_inicial = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'))
    desc_ajuste = serializers.CharField(max_length=200, required=False, allow_blank=True)


class Cierre(serializers.Serializer):
    caja = serializers.IntegerField(min_value=1)
    monto_cierre_real = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'))
    observaciones_cierre = serializers.CharField(max_length=200, required=False, allow_blank=True)


class PanelCajaView(APIView):
    permission_classes = [IsOperationalUser]

    def get(self, request):
        empleado = empleado_activo(request.user)
        ids = Historial_Caja.objects.filter(empleado_hc=empleado, tipo_event_caja__nombre_evento='APERTURA',
                                           DELETE_Hcaja=False).values('caja_hc_id')
        cajas = list(Cajas.objects.filter(pk__in=ids, estado_caja__nombre_estado='ABIERTO', DELETE_Caja=False)[:2])
        if len(cajas) > 1:
            raise serializers.ValidationError({'detail': 'Hay más de una caja abierta para este empleado.'})
        if not cajas:
            return Response({'caja': None})
        caja = cajas[0]
        return Response({'caja': caja.pk, 'apertura': str(caja.monto_apertura_caja),
                         'teorico': str(caja.monto_teorico_caja)})

    @transaction.atomic
    def post(self, request):
        empleado = empleado_activo(request.user)
        accion = request.data.get('accion')
        if accion not in ('abrir', 'cerrar'):
            raise serializers.ValidationError({'accion': 'Usa abrir o cerrar.'})
        entrada = (Apertura if accion == 'abrir' else Cierre)(data=request.data)
        entrada.is_valid(raise_exception=True)
        # Serializa aperturas y cierres de este panel.
        estado = Estados.objects.select_for_update().filter(nombre_estado='ABIERTO').first()
        if not estado:
            raise serializers.ValidationError({'detail': 'Prepara los datos de referencia de caja.'})
        try:
            if accion == 'abrir':
                caja = services.abrir_caja_service(entrada.validated_data['monto_inicial'],
                                                  entrada.validated_data.get('desc_ajuste', ''), empleado)
                return Response({'caja': caja.pk}, status=status.HTTP_201_CREATED)
            actual = caja_abierta(empleado, lock=True)
            if actual.pk != entrada.validated_data['caja']:
                raise serializers.ValidationError({'detail': 'La caja cambió. Actualiza el estado.'})
            caja = services.cerrar_caja_service(entrada.validated_data['monto_cierre_real'],
                                                entrada.validated_data.get('observaciones_cierre', ''), empleado)
            return Response({'caja': caja.pk, 'diferencia': str(caja.diferencia_caja)})
        except ValueError as exc:
            raise serializers.ValidationError({'detail': str(exc)}) from exc
        except (Estados.DoesNotExist, services.Tipo_Evento.DoesNotExist) as exc:
            raise serializers.ValidationError({'detail': 'Prepara los datos de referencia de caja.'}) from exc
