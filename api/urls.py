from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import live, scoring, views

app_name = "api"

urlpatterns = [
    path("live/", live.live_feed, name="live"),
    path("auth/google/", views.GoogleExchange.as_view(), name="auth_google"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth_refresh"),
    path("matches/<int:pk>/scoring/", scoring.ScoringSnapshot.as_view(), name="scoring"),
    path("matches/<int:pk>/balls/", scoring.RecordBall.as_view(), name="balls"),
    path("matches/<int:pk>/undo/", scoring.UndoBall.as_view(), name="undo"),
]
