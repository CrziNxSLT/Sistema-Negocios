"""Permisos de la API basados en el perfil guardado en el servidor."""
from rest_framework.permissions import BasePermission
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def has_role(user, roles):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_staff or user.is_superuser:
        return True
    return getattr(getattr(user, 'perfil', None), 'rol', None) in roles


class IsManager(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, {'JEFE', 'Gerente de Tienda'})


class IsOperationalUser(BasePermission):
    def has_permission(self, request, view):
        return has_role(request.user, {'JEFE', 'Gerente de Tienda', 'EMPLEADO'})


class IsManagerOrOperationalRead(IsOperationalUser):
    def has_permission(self, request, view):
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return super().has_permission(request, view)
        return IsManager().has_permission(request, view)


def role_required(roles):
    def decorate(view):
        @login_required
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not has_role(request.user, roles):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapped
    return decorate


manager_required = role_required({'JEFE', 'Gerente de Tienda'})
operational_required = role_required({'JEFE', 'Gerente de Tienda', 'EMPLEADO'})
