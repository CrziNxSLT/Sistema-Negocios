"""Gestión de clientes y perfil propio."""
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from autenticacion.permissions import IsManager
from HOME.models import Clientes, Productos, Transacciones_Puntos
from autenticacion.permissions import has_role


def resumen(cliente):
    usuario = cliente.user_cliente
    puntos = Transacciones_Puntos.objects.filter(cliente_trans_puntos=cliente,
        DELETE_Trans_Puntos=False).aggregate(total=Sum('puntos_transaccion'))['total'] or 0
    return {'id': cliente.pk, 'usuario': usuario.username, 'nombre': usuario.first_name,
            'apellido': usuario.last_name, 'email': usuario.email, 'dni': cliente.dni_cliente,
            'telefono': cliente.telefono_cliente, 'puntos': puntos}


class ClienteEntrada(serializers.Serializer):
    usuario = serializers.CharField(max_length=150, required=False, validators=[UnicodeUsernameValidator()])
    clave = serializers.CharField(write_only=True, min_length=8, max_length=128, required=False, trim_whitespace=False)
    nombre = serializers.CharField(max_length=150)
    apellido = serializers.CharField(max_length=150, allow_blank=True, required=False, default='')
    email = serializers.EmailField(required=False, allow_blank=True, default='')
    dni = serializers.CharField(max_length=50, allow_blank=True)
    telefono = serializers.CharField(max_length=50, allow_blank=True)

    def validate(self, data):
        if not self.instance:
            if not data.get('usuario') or not data.get('clave'):
                raise serializers.ValidationError('Usuario y clave son obligatorios al crear.')
            User = get_user_model()
            if User.objects.filter(username=data['usuario']).exists():
                raise serializers.ValidationError({'usuario': 'El usuario ya existe.'})
            user = User(username=data['usuario'], first_name=data['nombre'], last_name=data.get('apellido', ''), email=data.get('email', ''))
            try:
                password_validation.validate_password(data['clave'], user)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({'clave': exc.messages}) from exc
        elif 'usuario' in data or 'clave' in data:
            raise serializers.ValidationError('No se modifican credenciales desde este formulario.')
        return data

    def create(self, data):
        user = get_user_model().objects.create_user(username=data['usuario'], password=data['clave'],
            first_name=data['nombre'], last_name=data.get('apellido', ''), email=data.get('email', ''))
        return Clientes.objects.create(user_cliente=user, dni_cliente=data['dni'], telefono_cliente=data['telefono'])

    def update(self, instance, data):
        user = instance.user_cliente
        user.first_name, user.last_name, user.email = data['nombre'], data.get('apellido', ''), data.get('email', '')
        user.save(update_fields=['first_name', 'last_name', 'email'])
        instance.dni_cliente, instance.telefono_cliente = data['dni'], data['telefono']
        instance.save(update_fields=['dni_cliente', 'telefono_cliente'])
        return instance


class ClientesOperativosView(APIView):
    permission_classes = [IsManager]

    def get(self, request):
        q = request.query_params.get('q', '').strip()[:100]
        clientes = Clientes.objects.filter(DELETE_Cli=False).select_related('user_cliente')
        if q:
            clientes = clientes.filter(Q(user_cliente__username__icontains=q) | Q(user_cliente__first_name__icontains=q)
                | Q(user_cliente__last_name__icontains=q) | Q(dni_cliente__icontains=q))
        return Response([resumen(c) for c in clientes.order_by('-pk')[:100]])

    @transaction.atomic
    def post(self, request):
        entrada = ClienteEntrada(data=request.data)
        entrada.is_valid(raise_exception=True)
        try:
            cliente = entrada.save()
        except IntegrityError as exc:
            raise serializers.ValidationError({'usuario': 'El usuario ya existe.'}) from exc
        return Response(resumen(cliente), status=status.HTTP_201_CREATED)

    @transaction.atomic
    def put(self, request, pk=None):
        if pk is None:
            return Response({'detail': 'Indica un cliente.'}, status=status.HTTP_405_METHOD_NOT_ALLOWED)
        cliente = Clientes.objects.select_for_update().filter(pk=pk, DELETE_Cli=False).first()
        if not cliente:
            return Response({'detail': 'Cliente no encontrado.'}, status=status.HTTP_404_NOT_FOUND)
        entrada = ClienteEntrada(cliente, data=request.data)
        entrada.is_valid(raise_exception=True)
        return Response(resumen(entrada.save()))


class MiPerfilView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cliente = Clientes.objects.filter(user_cliente=request.user, DELETE_Cli=False).select_related('user_cliente').first()
        if not cliente:
            return Response({'detail': 'Perfil de cliente no disponible.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(resumen(cliente))


class CatalogoClienteView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not has_role(request.user, {'CLIENTE'}):
            return Response(status=status.HTTP_403_FORBIDDEN)
        q = request.query_params.get('q', '').strip()[:100]
        productos = Productos.objects.filter(DELETE_Prod=False, estado_producto__nombre_estado='ACTIVO',
                                              estado_producto__DELETE_Est=False)
        if q:
            productos = productos.filter(Q(nombre_producto__icontains=q) | Q(barcode__icontains=q))
        return Response([{'id': p.pk, 'nombre': p.nombre_producto, 'descripcion': p.descripcion_producto,
                          'precio': str(p.precio_unitario_venta_producto)}
                         for p in productos.order_by('nombre_producto', 'pk')[:100]])
