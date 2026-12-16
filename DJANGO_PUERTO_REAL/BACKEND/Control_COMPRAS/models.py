from django.conf import settings
from django.db import models


class OperacionCompra(models.Model):
    clave = models.UUIDField(unique=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    huella = models.CharField(max_length=64)
    compra = models.OneToOneField('HOME.Compras', null=True, on_delete=models.PROTECT)
    creada = models.DateTimeField(auto_now_add=True)
