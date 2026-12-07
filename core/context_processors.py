from django.conf import settings


def site(request):
    """Values every template needs: where the landing page lives."""
    return {"landing_url": settings.LANDING_URL}
