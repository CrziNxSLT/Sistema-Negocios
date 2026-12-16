from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.authtoken.models import Token
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

class CustomAuthToken(ObtainAuthToken):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'login'

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data,
                                           context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        token, created = Token.objects.get_or_create(user=user)
        
        # Aquí está la magia: añadimos el rol del perfil
        perfil = getattr(user, 'perfil', None)
        rol = perfil.rol if perfil and hasattr(perfil, 'rol') else 'CLIENTE'

        return Response({
            'token': token.key,
            'user_id': user.pk,
            'email': user.email,
            'rol': rol
        })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout(request):
    """Revoca el token presentado en la solicitud actual."""
    token = request.auth
    if token is not None and hasattr(token, 'delete'):
        token.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)
