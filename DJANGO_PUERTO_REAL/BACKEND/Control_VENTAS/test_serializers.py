from types import SimpleNamespace

from django.core import signing
from django.db.models import Sum
from rest_framework.test import APITestCase

from Control_VENTAS.serializers import VentaSerializer
from HOME.models import (
    Cajas,
    Clientes,
    Historial_Puntos,
    Historial_Stock,
    Stocks,
    Tipos_Movimientos,
    Transacciones_Puntos,
    Ventas,
)
from HOME.test_helpers import product_with_stock, state, user_with_role


class VentaSerializerLotTests(APITestCase):
    def setUp(self):
        self.user, self.employee, self.token = user_with_role("cajero", "EMPLEADO")
        self.customer_user, _, self.customer_token = user_with_role(
            "cliente", "CLIENTE"
        )
        self.customer = Clientes.objects.create(
            user_cliente=self.customer_user,
            dni_cliente="12345678",
            telefono_cliente="123456789",
        )
        self.product, self.first_lot = product_with_stock(state("ACTIVO"), quantity=3)
        self.first_lot.lote_stock = 1
        self.first_lot.save(update_fields=["lote_stock"])
        self.second_lot = Stocks.objects.create(
            producto_en_stock=self.product,
            cantidad_actual_stock=4,
            lote_stock=2,
            observaciones_stock="Segundo lote",
        )
        self.cashbox = Cajas.objects.create(
            total_gastos_caja="0.00",
            monto_apertura_caja="0.00",
            monto_cierre_caja="0.00",
            monto_teorico_caja="0.00",
            diferencia_caja="0.00",
            observaciones_caja="Prueba",
            estado_caja=state("ABIERTO"),
        )
        self.completed_state = state("COMPLETADA")
        self.cancelled_state = state("ANULADA")
        Tipos_Movimientos.objects.create(nombre_movimiento="VENTA")
        Tipos_Movimientos.objects.create(nombre_movimiento="MOV_STOCK_ENTRADA")
        Tipos_Movimientos.objects.create(nombre_movimiento="ACUMULACION_COMPRA")

    def test_sale_decrements_multiple_lots_and_uses_catalog_price(self):
        serializer = VentaSerializer(
            data={
                "cliente_venta": self.customer.pk,
                "empleado_venta": self.employee.pk,
                "caja_venta": self.cashbox.pk,
                "estado_venta": self.completed_state.pk,
                "detalles": [
                    {
                        "producto_det_vent": self.product.pk,
                        "cantidad_det_vent": 5,
                        "precio_unitario_det_vent": "0.01",
                    }
                ],
            },
            context={"request": SimpleNamespace(user=self.user)},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)
        venta = serializer.save(empleado_venta=self.employee)

        self.first_lot.refresh_from_db()
        self.second_lot.refresh_from_db()
        self.assertEqual(self.first_lot.cantidad_actual_stock, 0)
        self.assertEqual(self.second_lot.cantidad_actual_stock, 2)
        self.assertEqual(str(venta.total_venta), "150.00")
        self.assertEqual(str(venta.detalles.get().precio_unitario_det_vent), "30.00")
        self.assertEqual(
            list(
                Historial_Stock.objects.filter(stock_hs__producto_en_stock=self.product)
                .order_by("stock_hs__lote_stock")
                .values_list("cantidad_hstock", flat=True)
            ),
            ["-3", "-2"],
        )

    def test_api_sets_authenticated_employee_and_completed_state(self):
        _, other_employee, _ = user_with_role("otro-cajero", "EMPLEADO")
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

        response = self.client.post(
            "/api/ventas/ventas/",
            {
                "cliente_venta": self.customer.pk,
                "empleado_venta": other_employee.pk,
                "caja_venta": self.cashbox.pk,
                "estado_venta": self.cancelled_state.pk,
                "detalles": [
                    {"producto_det_vent": self.product.pk, "cantidad_det_vent": 1}
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201, response.data)
        sale = Ventas.objects.get(pk=response.data["id_venta"])
        self.assertEqual(sale.empleado_venta, self.employee)
        self.assertEqual(sale.estado_venta.nombre_estado, "COMPLETADA")

    def test_cancel_sale_restores_its_lots_and_reverses_qr_points(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post(
            "/api/ventas/ventas/",
            {
                "cliente_venta": self.customer.pk,
                "empleado_venta": self.employee.pk,
                "caja_venta": self.cashbox.pk,
                "estado_venta": self.cancelled_state.pk,
                "detalles": [
                    {"producto_det_vent": self.product.pk, "cantidad_det_vent": 5}
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        sale = Ventas.objects.get(pk=response.data["id_venta"])
        qr = signing.dumps({"venta_id": sale.pk})

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Token {self.customer_token.key}"
        )
        points_response = self.client.post(
            "/api/fidelizacion/load_points_qr/", {"token": qr}, format="json"
        )
        self.assertEqual(points_response.status_code, 200, points_response.data)

        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        cancel_response = self.client.patch(
            f"/api/ventas/ventas/{sale.pk}/",
            {"estado_venta": self.cancelled_state.pk},
            format="json",
        )

        self.assertEqual(cancel_response.status_code, 200, cancel_response.data)
        self.first_lot.refresh_from_db()
        self.second_lot.refresh_from_db()
        self.assertEqual(self.first_lot.cantidad_actual_stock, 3)
        self.assertEqual(self.second_lot.cantidad_actual_stock, 4)
        self.assertEqual(
            Transacciones_Puntos.objects.filter(
                cliente_trans_puntos=self.customer
            ).aggregate(total=Sum("puntos_transaccion"))["total"],
            0,
        )
        self.assertEqual(Historial_Puntos.objects.count(), 2)

    def test_invalid_sale_state_returns_validation_error(self):
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")
        response = self.client.post(
            "/api/ventas/ventas/",
            {
                "cliente_venta": self.customer.pk,
                "caja_venta": self.cashbox.pk,
                "estado_venta": self.completed_state.pk,
                "detalles": [
                    {"producto_det_vent": self.product.pk, "cantidad_det_vent": 1}
                ],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        sale_id = response.data["id_venta"]

        invalid_response = self.client.patch(
            f"/api/ventas/ventas/{sale_id}/",
            {"estado_venta": "invalid"},
            format="json",
        )

        self.assertEqual(invalid_response.status_code, 400, invalid_response.data)
