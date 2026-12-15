from django.test import TestCase
from HOME.tasks import revisar_stock_bajo
from HOME.test_helpers import product_with_stock, state
from DJANGO_PUERTO_REAL.monitoring import scrub_event


class TaskTests(TestCase):
    def test_low_stock_ignores_deleted_lots(self):
        product, stock = product_with_stock(state('Activo'), quantity=2)
        product.low_stock_threshold = 2
        product.save()
        self.assertEqual(revisar_stock_bajo.run(), [
            {'id_producto': product.pk, 'total_stock': 2}
        ])
        stock.DELETE_Stock = True
        stock.save()
        self.assertEqual(revisar_stock_bajo.run()[0]['total_stock'], 0)

    def test_scrub_event(self):
        event = {'message': 'error', 'user': {'id': 1}, 'request': {}, 'extra': {}}
        self.assertEqual(scrub_event(event, None), {'message': 'error'})
