from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import live, matches, scoring, tournaments, views

app_name = "api"

urlpatterns = [
    path("live/", live.live_feed, name="live"),
    path("auth/google/", views.GoogleExchange.as_view(), name="auth_google"),
    path("auth/app/", views.AppExchange.as_view(), name="auth_app"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth_refresh"),
    path("me/", views.Me.as_view(), name="me"),
    path("tournaments/", tournaments.Tournaments.as_view(), name="tournaments"),
    path("tournaments/<slug:slug>/", tournaments.TournamentDetail.as_view(), name="tournament"),
    path("matches/", matches.Matches.as_view(), name="matches"),
    path("matches/<int:pk>/", matches.MatchDetail.as_view(), name="match"),
    path("matches/<int:pk>/setup/", matches.MatchSetup.as_view(), name="setup"),
    path("matches/<int:pk>/names/", matches.MatchNames.as_view(), name="names"),
    path("matches/<int:pk>/sync/", matches.MatchSync.as_view(), name="sync"),
    path("matches/<int:pk>/scoring/", scoring.ScoringSnapshot.as_view(), name="scoring"),
    path("matches/<int:pk>/balls/", scoring.RecordBall.as_view(), name="balls"),
    path("matches/<int:pk>/undo/", scoring.UndoBall.as_view(), name="undo"),
]
