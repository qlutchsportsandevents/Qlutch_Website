from django.urls import path

from . import staff_views as views

app_name = "staff"

urlpatterns = [
    path("", views.index, name="index"),
    path("t/new/", views.tournament_new, name="tournament_new"),
    path("t/<slug:slug>/", views.tournament, name="tournament"),
    path("t/<slug:slug>/edit/", views.tournament_edit, name="tournament_edit"),
    path("t/<slug:slug>/status/", views.tournament_status, name="tournament_status"),
    path("t/<slug:slug>/publish/", views.tournament_publish, name="tournament_publish"),
    path("t/<slug:slug>/crew/", views.crew, name="crew"),
    path("t/<slug:slug>/crew/admins/", views.admin_action, name="admin_action"),
    path("t/<slug:slug>/scorers/", views.tournament_scorers, name="tournament_scorers"),
    path("t/<slug:slug>/teams/", views.teams, name="teams"),
    path("t/<slug:slug>/teams/<int:pk>/", views.registration_action, name="registration"),
    path("t/<slug:slug>/teams/<int:pk>/squad/", views.squad, name="squad"),
    path("t/<slug:slug>/fixtures/", views.fixtures, name="fixtures"),
    path("t/<slug:slug>/awards/", views.awards, name="awards"),
    path("t/<slug:slug>/awards/action/", views.awards_action, name="awards_action"),
    path("t/<slug:slug>/mvp/", views.mvp, name="mvp"),
    path("m/<int:pk>/", views.match_edit, name="match"),
    path("m/<int:pk>/action/", views.match_action, name="match_action"),
]
