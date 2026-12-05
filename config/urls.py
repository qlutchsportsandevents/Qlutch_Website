from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    # Email + password sign-in for now; Google sign-in (allauth) replaces it in M7.
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("score/", include("matches.urls")),
    path("m/", include("matches.public_urls")),
    path("t/", include("tournaments.urls")),
    path("staff/", include("tournaments.staff_urls")),
    path("", include("core.urls")),
]
