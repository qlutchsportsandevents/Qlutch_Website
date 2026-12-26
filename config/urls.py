from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts.views import SignInView
from tournaments.views import captain

urlpatterns = [
    path("admin/", admin.site.urls),
    # Our sign-in page (Google button + a staff password form) comes before allauth's URLs,
    # which supply the Google flow at /accounts/google/login/.
    path("accounts/login/", SignInView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/", include("allauth.urls")),
    path("captain/", captain, name="captain"),
    path("api/v1/", include("api.urls")),
    path("score/", include("matches.urls")),
    path("m/", include("matches.public_urls")),
    path("x/", include("matches.shared_urls")),
    path("t/", include("tournaments.urls")),
    path("staff/", include("tournaments.staff_urls")),
    path("", include("organisers.urls")),
    path("", include("corporate.urls")),
    path("", include("accounts.urls")),
    path("", include("teams.urls")),
    path("", include("core.urls")),
]
