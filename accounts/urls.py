from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("me/", views.me, name="me"),
    path("app/sign-in/", views.app_sign_in, name="app_sign_in"),
    path("delete-account/", views.delete_account, name="delete_account"),
    path("privacy/", views.privacy, name="privacy"),
    path("rules/", views.rules, name="rules"),
    path("p/<slug:slug>/", views.player, name="player"),
]
