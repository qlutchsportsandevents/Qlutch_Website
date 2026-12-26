from django.urls import path

from . import views

app_name = "corporate"

urlpatterns = [
    path("corporate/", views.form, name="form"),
    path("corporate/thanks/", views.thanks, name="thanks"),
    path("staff/companies/", views.replies, name="replies"),
    path("staff/companies/download/", views.download, name="download"),
    path("staff/companies/<int:pk>/status/", views.status, name="status"),
]
