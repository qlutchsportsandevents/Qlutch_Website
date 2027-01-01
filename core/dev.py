"""Only for config.settings.dev."""

from django.http import HttpResponse

APP_PREVIEW = "http://localhost:8081"


def allow_app_preview(get_response):
    """Let the app's web preview call the API on this machine."""

    def middleware(request):
        if request.headers.get("Origin") != APP_PREVIEW or not request.path.startswith("/api/"):
            return get_response(request)
        response = HttpResponse() if request.method == "OPTIONS" else get_response(request)
        response["Access-Control-Allow-Origin"] = APP_PREVIEW
        response["Access-Control-Allow-Headers"] = "authorization, content-type, x-qlutch-app"
        response["Access-Control-Allow-Methods"] = "GET, POST, DELETE"
        return response

    return middleware
