from django.core.management.base import BaseCommand
from HOME.tasks import revisar_stock_bajo


class Command(BaseCommand):
    help = 'Encola una revisión de stock bajo mediante Celery.'

    def handle(self, *args, **options):
        task = revisar_stock_bajo.delay()
        self.stdout.write(f'Tarea encolada: {task.id}')
