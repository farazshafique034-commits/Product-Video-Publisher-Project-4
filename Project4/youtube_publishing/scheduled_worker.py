import re
from io import BytesIO

import httplib2
from django.utils import timezone
from google.oauth2.credentials import Credentials
from google_auth_httplib2 import AuthorizedHttp
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseUpload

from . import views
from .models import ScheduledUpload, YouTubeConnection

State = ScheduledUpload.State


def youtube_session(connection):
    if hasattr(views, "saved_video_file"):
        web = views.client_config()
        credentials = Credentials(
            token=None,
            refresh_token=views.cipher().decrypt(
                connection.encrypted_token.encode()
            ).decode(),
            token_uri=views.TOKEN_URI,
            client_id=web["client_id"],
            client_secret=web["client_secret"],
            scopes=views.SCOPES,
        )
        client = build(
            "youtube", "v3", cache_discovery=False,
            http=AuthorizedHttp(credentials, http=httplib2.Http(timeout=45)),
        )
        return client, views.saved_video_file

    from . import service

    return service.client_for_connection(connection), service.video_file


def apply_thumbnail(client, job, video_id):
    if not job.thumbnail_id:
        return ""
    try:
        photo = job.thumbnail
        if photo.product_id != job.video.product_id:
            return "Video uploaded. The selected thumbnail belongs to a different product."
        with photo.file.open("rb") as source:
            image = source.read()
        media = MediaIoBaseUpload(BytesIO(image), mimetype=photo.content_type)
        client.thumbnails().set(videoId=video_id, media_body=media).execute()
    except Exception:
        return "Video uploaded. The thumbnail could not be set. Check YouTube Studio."
    return ""


def run_due_upload():
    now = timezone.now()
    due = ScheduledUpload.objects.filter(state=State.SCHEDULED, run_at__lte=now)
    pk = due.order_by("run_at", "pk").values_list("pk", flat=True).first()
    if pk is None or not due.filter(pk=pk).update(state=State.UPLOADING, detail=""):
        return False

    job = ScheduledUpload.objects.select_related("video__product").get(pk=pk)
    attempted_upload = False

    try:
        connection = YouTubeConnection.objects.get(
            owner_id=job.video.product.owner_id,
            channel_id=job.channel_id,
        )
        client, video_file = youtube_session(connection)
        channels = client.channels().list(part="id", mine=True).execute().get("items", [])
        if not any(channel["id"] == job.channel_id for channel in channels):
            raise ValueError("The connected channel changed.")

        with video_file(job.video) as path:
            media = MediaFileUpload(
                str(path), mimetype="video/mp4",
                chunksize=8 * 1024 * 1024, resumable=True,
            )
            snippet = {
                "title": job.title,
                "description": job.description,
                "categoryId": "22",
            }
            if job.tags:
                snippet["tags"] = job.tags

            request = client.videos().insert(
                part="snippet,status",
                body={
                    "snippet": snippet,
                    "status": {
                        "privacyStatus": job.visibility,
                        "selfDeclaredMadeForKids": job.made_for_kids,
                    },
                },
                media_body=media,
            )

            attempted_upload = True
            result = None
            while result is None:
                _, result = request.next_chunk(num_retries=0)

            video_id = result.get("id", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
                raise ValueError("Invalid video ID returned.")

        reported = result.get("status", {}).get("privacyStatus", "")
        if reported not in ScheduledUpload.Visibility.values:
            reported = ""
    except Exception as error:
        if attempted_upload:
            state = State.REVIEW
            detail = "YouTube did not confirm the result. Check YouTube Studio before uploading again."
        else:
            state = State.FAILED
            detail = f"Check the saved MP4 and YouTube connection. ({type(error).__name__})"
        ScheduledUpload.objects.filter(pk=pk).update(state=state, detail=detail)
        return True

    ScheduledUpload.objects.filter(pk=pk).update(
        state=State.UPLOADED, youtube_id=video_id, reported_visibility=reported,
        detail="Checking the custom thumbnail." if job.thumbnail_id else "",
    )
    if job.thumbnail_id:
        detail = apply_thumbnail(client, job, video_id)
        ScheduledUpload.objects.filter(pk=pk).update(detail=detail)
    return True
