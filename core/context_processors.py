from urllib.parse import quote

from django.conf import settings


def site(request):
    """Values every template needs: where the landing page lives, and this page's one address.

    The site also answers on Vercel's own hostnames, so each page names the address search
    engines should show. The query string is left out: it never makes a different page.
    """
    return {
        "landing_url": settings.LANDING_URL,
        "canonical_url": settings.SITE_URL.rstrip("/") + quote(request.path),
    }
