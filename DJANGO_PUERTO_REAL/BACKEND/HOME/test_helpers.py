"""Datos mínimos compartidos por las pruebas de integración."""
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from HOME.models import (Categorias_Productos, Empleados, Estados, Productos,
                         Stocks, Tipos_Estados)


def user_with_role(username, role):
    user = get_user_model().objects.create_user(username=username, password="test-password")
    user.perfil.rol = role
    user.perfil.save()
    employee = None
    if role in {"JEFE", "EMPLEADO"}:
        employee = Empleados.objects.create(user_empleado=user, dni_empleado=username,
                                            telefono_empleado="123")
    return user, employee, Token.objects.create(user=user)


def state(name):
    kind, _ = Tipos_Estados.objects.get_or_create(nombre_tipo_estado="Pruebas")
    return Estados.objects.create(nombre_estado=name, tipo_estado=kind)


def product_with_stock(status, quantity=5):
    category = Categorias_Productos.objects.create(nombre_categoria="Pruebas")
    product = Productos.objects.create(nombre_producto="Producto", descripcion_producto="",
        precio_unitario_compra_producto="20.00", precio_unitario_venta_producto="30.00",
        categoria_producto=category, estado_producto=status)
    stock = Stocks.objects.create(producto_en_stock=product, cantidad_actual_stock=quantity,
                                  lote_stock=1, observaciones_stock="")
    return product, stock
