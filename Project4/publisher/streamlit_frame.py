import os

DASHBOARD_ORIGIN = "http://127.0.0.1:8510"
EMBED_PREFIXES = ("/accounts/", "/products/", "/product-images/", "/schedule/", "/insights/")
YOUTUBE_PAGES = {"/youtube/", "/youtube/upload/"}


class PublisherFrameMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path
        if (
            os.environ.get("PROJECT4_STREAMLIT_EMBED") == "1"
            and request.get_host() == "127.0.0.1:8010"
            and (path == "/" or path in YOUTUBE_PAGES or path.startswith(EMBED_PREFIXES))
            and "Content-Security-Policy" not in response
        ):
            response.headers.pop("X-Frame-Options", None)
            response["Content-Security-Policy"] = f"frame-ancestors {DASHBOARD_ORIGIN}"
        return response
