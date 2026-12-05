from django.urls import path

from . import views

app_name = "scorer"

urlpatterns = [
    path("", views.my_matches, name="matches"),
    path("<int:pk>/", views.screen, name="screen"),
    path("<int:pk>/squad/", views.squad, name="squad"),
    path("<int:pk>/toss/", views.toss, name="toss"),
    path("<int:pk>/ball/", views.ball, name="ball"),
    path("<int:pk>/undo/", views.undo, name="undo"),
    path("<int:pk>/bowl-out/", views.bowl_out, name="bowl_out"),
]
