from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
import ssl
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener

import certifi

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import TemporaryUploadedFile

from .forms import MAX_VIDEO_BYTES

SAMPLE_VIDEO_URL = (
    "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4"
)


class VideoImportError(Exception):
    pass


def validate_source(url):
    try:
        source = urlsplit(url)
    except ValueError as error:
        raise ValidationError("Enter a valid video link.") from error

    if (
        source.scheme != "https"
        or source.netloc.lower() not in settings.VIDEO_IMPORT_ALLOWED_HOSTS
        or source.fragment
    ):
        raise ValidationError(
            "Use a direct HTTPS video link from an approved source."
        )


class VideoImportForm(forms.Form):
    title = forms.CharField(max_length=150, label="Video title")
    source_url = forms.URLField(
        label="Direct MP4 link",
        assume_scheme="https",
        validators=[validate_source],
    )


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def download_video(url):
    validate_source(url)
    output = TemporaryUploadedFile("imported.mp4", "video/mp4", 0, None)

    try:
        tls = HTTPSHandler(context=ssl.create_default_context(cafile=certifi.where()))
        opener = build_opener(ProxyHandler({}), NoRedirects(), tls)
        request = Request(url, headers={"Accept": "video/mp4, application/octet-stream"})
        deadline = monotonic() + 45

        with opener.open(request, timeout=8) as response:
            if (
                response.status != 200
                or response.headers.get_content_type()
                not in {"video/mp4", "application/octet-stream"}
            ):
                raise VideoImportError("The link did not return a downloadable MP4.")

            declared_size = response.headers.get("Content-Length", "")
            if declared_size.isdecimal() and int(declared_size) > MAX_VIDEO_BYTES:
                raise VideoImportError("The video exceeds the 50 MiB import limit.")

            while chunk := response.read1(64 * 1024):
                if monotonic() > deadline:
                    raise VideoImportError("The source was too slow. Try again or upload the MP4.")
                output.size += len(chunk)
                if output.size > MAX_VIDEO_BYTES:
                    raise VideoImportError("The video exceeds the 50 MiB import limit.")
                output.write(chunk)

        output.seek(0)
        return output
    except HTTPError as error:
        error.close()
        output.close()
        raise VideoImportError(
            "The source refused the download or redirected it. Use a direct MP4 link."
        ) from None
    except (URLError, OSError):
        output.close()
        raise VideoImportError("Could not download the video from that source.") from None
    except Exception:
        output.close()
        raise
