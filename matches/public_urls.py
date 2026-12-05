from django.urls import path

from . import public_views as views

app_name = "public"

urlpatterns = [
    path("<int:pk>/", views.live, name="live"),
    path("<int:pk>/live/", views.live_fragment, name="live_fragment"),
    path("<int:pk>/scorecard/", views.scorecard_page, name="scorecard"),
    path("<int:pk>/overs/", views.overs_page, name="overs"),
]
