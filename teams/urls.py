from django.urls import path

from . import views

app_name = "teams"

urlpatterns = [
    path("teams/new/", views.new, name="new"),
    path("teams/<slug:slug>/", views.detail, name="detail"),
    path("teams/<slug:slug>/manage/", views.manage, name="manage"),
    path("teams/<slug:slug>/action/", views.action, name="action"),
    path("join/<str:token>/", views.join, name="join"),
]
