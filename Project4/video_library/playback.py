import re

from django.core.files.storage import FileSystemStorage
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse

from .storage import r2_connection


def local_video_storage():
    from django.conf import settings

    return FileSystemStorage(location=settings.VIDEO_LOCAL_ROOT)


def r2_preview_url(object_key):
    client, bucket = r2_connection()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": object_key},
        ExpiresIn=300,
    )


def file_chunks(source, remaining):
    try:
        while remaining > 0:
            chunk = source.read(min(64 * 1024, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        source.close()


def local_video_response(request, object_key):
    storage = local_video_storage()
    try:
        size = storage.size(object_key)
    except FileNotFoundError as error:
        raise Http404("Video file unavailable.") from error

    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", request.headers.get("Range", ""))
    if match and any(match.groups()):
        first, last = match.groups()
        if first:
            start = int(first)
            end = min(int(last), size - 1) if last else size - 1
        else:
            start = max(0, size - int(last))
            end = size - 1

        if start >= size or start > end:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
        else:
            length = end - start + 1
            if request.method == "HEAD":
                response = HttpResponse(status=206, content_type="video/mp4")
            else:
                try:
                    source = storage.open(object_key, "rb")
                except FileNotFoundError as error:
                    raise Http404("Video file unavailable.") from error
                source.seek(start)
                response = StreamingHttpResponse(
                    file_chunks(source, length),
                    status=206,
                    content_type="video/mp4",
                )
                response._resource_closers.append(source.close)
            response["Content-Range"] = f"bytes {start}-{end}/{size}"
            response["Content-Length"] = str(length)
    elif request.method == "HEAD":
        response = HttpResponse(content_type="video/mp4")
        response["Content-Length"] = str(size)
    else:
        try:
            source = storage.open(object_key, "rb")
        except FileNotFoundError as error:
            raise Http404("Video file unavailable.") from error
        response = FileResponse(source, content_type="video/mp4")

    response["Accept-Ranges"] = "bytes"
    return response
