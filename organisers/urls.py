from django.urls import path

from . import views

app_name = "organisers"

urlpatterns = [
    path("staff/organisers/", views.index, name="index"),
    path("staff/organisers/<slug:slug>/", views.people, name="people"),
    path("o/<slug:slug>/", views.public, name="public"),
    path("invite/<str:token>/", views.invite, name="invite"),
]
