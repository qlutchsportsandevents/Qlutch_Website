from django.urls import path

from . import views

app_name = "tournaments"

urlpatterns = [
    path("<slug:slug>/", views.overview, name="overview"),
    path("<slug:slug>/table/", views.table, name="table"),
    path("<slug:slug>/leaders/", views.leaders, name="leaders"),
    path("<slug:slug>/register/", views.register, name="register"),
    path("<slug:slug>/spin/", views.spin, name="spin"),
]
