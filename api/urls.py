from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

app_name = "api"

urlpatterns = [
    path("auth/google/", views.GoogleExchange.as_view(), name="auth_google"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth_refresh"),
]
