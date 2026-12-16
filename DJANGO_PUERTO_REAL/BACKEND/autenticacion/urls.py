from django.urls import path
from .api_views import CustomAuthToken, logout

urlpatterns = [
    # URLs de API
    path('api/login/', CustomAuthToken.as_view(), name='api_login'),
    path('api/logout/', logout, name='api_logout'),
    ]

