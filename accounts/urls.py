from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("me/", views.me, name="me"),
    path("p/<slug:slug>/", views.player, name="player"),
]
