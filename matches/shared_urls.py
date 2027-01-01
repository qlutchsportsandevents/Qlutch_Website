"""Quick matches, by the code in their link: /x/<code>/."""

from django.urls import path

from . import public_views as views

app_name = "shared"

urlpatterns = [
    path("<str:code>/", views.live, name="match"),
    path("<str:code>/live/", views.live_fragment, name="live_fragment"),
    path("<str:code>/scorecard/", views.scorecard_page, name="scorecard"),
    path("<str:code>/overs/", views.overs_page, name="overs"),
    path("<str:code>/report/", views.report, name="report"),
]
