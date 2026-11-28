import base64
import hashlib
import json
import re
import time
from contextlib import contextmanager
from pathlib import Path
from secrets import compare_digest
from tempfile import TemporaryDirectory

from cryptography.fernet import Fernet
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from video_library.models import ProductVideo
from video_library.playback import local_video_storage
from video_library.storage import r2_connection

from .models import PrivateUpload, YouTubeConnection

CALLBACK = "http://127.0.0.1:8010/youtube/callback/"
TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.upload",
]


def client_config():
    path = settings.BASE_DIR / ".google-oauth-client.json"
    web = json.loads(path.read_text(encoding="utf-8"))["web"]
    return {
        "client_id": web["client_id"],
        "client_secret": web["client_secret"],
        "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_uri": TOKEN_URI,
    }


def oauth_flow(**kwargs):
    flow = Flow.from_client_config({"web": client_config()}, scopes=SCOPES, **kwargs)
    flow.redirect_uri = CALLBACK
    return flow


def cipher():
    material = f"project4/youtube-token/v1:{settings.SECRET_KEY}".encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(material).digest()))


def api(credentials):
    return build("youtube", "v3", credentials=credentials, cache_discovery=False)


@contextmanager
def saved_video_file(video):
    if video.storage_backend == "local":
        yield Path(local_video_storage().path(video.object_key))
    else:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "video.mp4"
            client, bucket = r2_connection()
            client.download_file(bucket, video.object_key, str(path))
            yield path


class UploadForm(forms.Form):
    video = forms.ModelChoiceField(queryset=ProductVideo.objects.none())
    title = forms.CharField(max_length=100)
    audience = forms.ChoiceField(
        label="Is this video made for kids?",
        choices=[("", "Choose an audience"), ("no", "No"), ("yes", "Yes")],
    )

    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["video"].queryset = ProductVideo.objects.filter(product__owner=owner)


@login_required
@require_safe
def studio(request):
    return render(request, "youtube_publishing/studio.html", {
        "connection": YouTubeConnection.objects.filter(owner=request.user).first(),
        "form": UploadForm(owner=request.user),
        "uploads": PrivateUpload.objects.filter(video__product__owner=request.user)
        .select_related("video").order_by("-created_at"),
    })


@login_required
@require_POST
def connect(request):
    flow = oauth_flow(autogenerate_code_verifier=True)
    url, state = flow.authorization_url(access_type="offline", prompt="consent")
    request.session["youtube_oauth"] = {
        "state": state,
        "verifier": flow.code_verifier,
        "started": time.time(),
    }
    return redirect(url)


@login_required
@require_safe
@never_cache
def callback(request):
    pending = request.session.pop("youtube_oauth", None)
    state = request.GET.get("state", "")
    code = request.GET.get("code")
    if (
        not pending or not code or not state.isascii()
        or time.time() - pending["started"] > 600
        or not compare_digest(state, pending["state"])
    ):
        messages.error(request, "Authorization was cancelled or expired. Try Connect YouTube again.")
        return redirect("youtube_studio")

    try:
        flow = oauth_flow(code_verifier=pending["verifier"])
        flow.fetch_token(code=code, timeout=20)
        credentials = flow.credentials
        channels = api(credentials).channels().list(
            part="id,snippet", mine=True, maxResults=1,
        ).execute().get("items", [])
        if not channels:
            messages.error(request, "No YouTube channel was found for the Google account you selected.")
            return redirect("youtube_studio")
        if not credentials.refresh_token:
            messages.error(request, "Google did not grant offline access. Connect again and approve the requested access.")
            return redirect("youtube_studio")
        channel = channels[0]
        YouTubeConnection.objects.update_or_create(owner=request.user, defaults={
            "channel_id": channel["id"],
            "channel_title": channel["snippet"]["title"],
            "encrypted_token": cipher().encrypt(credentials.refresh_token.encode()).decode(),
        })
    except Exception as error:
        messages.error(request, f"Google connection failed ({type(error).__name__}).")
    else:
        messages.success(request, "YouTube channel connected.")
    return redirect("youtube_studio")


@login_required
@require_POST
def upload(request):
    form = UploadForm(request.POST, owner=request.user)
    connection = YouTubeConnection.objects.filter(owner=request.user).first()
    if not connection or not form.is_valid():
        messages.error(request, "Connect YouTube, select a saved video, and fill in the upload form.")
        return redirect("youtube_studio")

    data = form.cleaned_data
    video = data["video"]
    record = None
    try:
        web = client_config()
        credentials = Credentials(
            token=None,
            refresh_token=cipher().decrypt(connection.encrypted_token.encode()).decode(),
            token_uri=TOKEN_URI,
            client_id=web["client_id"],
            client_secret=web["client_secret"],
            scopes=SCOPES,
        )
        with saved_video_file(video) as path:
            media = MediaFileUpload(str(path), mimetype="video/mp4", resumable=True)
            record, created = PrivateUpload.objects.get_or_create(
                video=video, defaults={"channel_id": connection.channel_id},
            )
            if not created:
                messages.error(request, "This video already has an upload record. Check the status below.")
                return redirect("youtube_studio")

            job = api(credentials).videos().insert(
                part="snippet,status",
                body={
                    "snippet": {"title": data["title"], "categoryId": "22"},
                    "status": {
                        "privacyStatus": "private",
                        "selfDeclaredMadeForKids": data["audience"] == "yes",
                    },
                },
                media_body=media,
            )
            result = None
            while result is None:
                _, result = job.next_chunk(num_retries=0)
            video_id = result.get("id", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
                raise ValueError("Missing YouTube video ID.")
            record.youtube_id = video_id
            record.state = "uploaded"
            record.save(update_fields=["youtube_id", "state"])
    except Exception:
        if record is not None:
            PrivateUpload.objects.filter(pk=record.pk).update(state="review")
            messages.error(request, "Upload could not be confirmed. Check YouTube Studio for the result.")
        else:
            messages.error(request, "Upload could not start. Check that the saved video is available.")
    else:
        messages.success(request, "Private video uploaded.")
    return redirect("youtube_studio")
