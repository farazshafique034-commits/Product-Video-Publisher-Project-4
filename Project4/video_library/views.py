import logging

from botocore.exceptions import BotoCoreError, ClientError
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, transaction
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from catalog.models import Product

from .forms import VideoUploadForm
from .importing import SAMPLE_VIDEO_URL, VideoImportError, VideoImportForm, download_video
from .models import ProductVideo
from .playback import local_video_response, local_video_storage, r2_preview_url
from .storage import VideoStorageError, discard_video, upload_video

logger = logging.getLogger(__name__)


def owned_video(request, pk):
    return get_object_or_404(
        ProductVideo.objects.select_related("product"),
        pk=pk,
        product__owner=request.user,
    )


def store_video(video, upload):
    if video.storage_backend == "local":
        try:
            video.object_key = local_video_storage().save(video.object_key, upload)
        except OSError:
            logger.exception("Local upload failed for video %s", video.pk)
            raise VideoStorageError("The video could not be saved on this Mac.") from None
    elif video.storage_backend == "r2":
        upload_video(video.object_key, upload)
    else:
        raise VideoStorageError("Check the VIDEO_STORAGE_BACKEND setting.")


def remove_stored_file(backend, object_key):
    if backend == "local":
        try:
            local_video_storage().delete(object_key)
        except OSError:
            logger.exception("Could not remove local video %s", object_key)
    else:
        discard_video(object_key)


def save_product_video(product, title, upload):
    video = ProductVideo(
        product=product,
        title=title,
        size_bytes=upload.size,
        storage_backend=settings.VIDEO_STORAGE_BACKEND,
    )
    video.object_key = f"videos/{product.pk}/{video.pk}.mp4"

    store_video(video, upload)
    try:
        video.save(force_insert=True)
    except DatabaseError:
        logger.exception("Could not save video %s", video.pk)
        remove_stored_file(video.storage_backend, video.object_key)
        raise VideoStorageError("The video record could not be saved. Please try again.") from None


@login_required
@require_http_methods(["GET", "POST"])
def product_videos(request, pk):
    product = get_object_or_404(Product, pk=pk, owner=request.user)
    form = VideoUploadForm()

    if request.method == "POST":
        form = VideoUploadForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                save_product_video(product, form.cleaned_data["title"], form.cleaned_data["video"])
            except VideoStorageError as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, "Video uploaded.")
                return redirect("product_videos", pk=product.pk)

    return render(request, "video_library/product_videos.html", {
        "product": product,
        "form": form,
        "videos": product.videos.all(),
    })


@login_required
@require_http_methods(["GET", "POST"])
def import_product_video(request, pk):
    product = get_object_or_404(Product, pk=pk, owner=request.user)
    form = VideoImportForm()

    if request.method == "POST":
        data = request.POST
        if settings.DEBUG and "use_sample" in data:
            data = {"title": "Video import test", "source_url": SAMPLE_VIDEO_URL}
        form = VideoImportForm(data)

        if form.is_valid():
            title = form.cleaned_data["title"]
            try:
                with download_video(form.cleaned_data["source_url"]) as upload:
                    upload_form = VideoUploadForm({"title": title}, {"video": upload})
                    if not upload_form.is_valid():
                        raise VideoImportError(upload_form.errors["video"][0])
                    save_product_video(product, title, upload_form.cleaned_data["video"])
            except (VideoImportError, VideoStorageError) as error:
                form.add_error(None, str(error))
            else:
                messages.success(request, "Video imported and ready to preview.")
                return redirect("product_videos", pk=product.pk)

    return render(request, "video_library/import_video.html", {
        "product": product,
        "form": form,
        "show_sample": settings.DEBUG,
    })


@login_required
@require_safe
@never_cache
def preview_video(request, pk):
    video = owned_video(request, pk)
    if video.storage_backend == "local":
        return local_video_response(request, video.object_key)

    try:
        return redirect(r2_preview_url(video.object_key))
    except (VideoStorageError, BotoCoreError, ClientError):
        logger.exception("Could not create a preview for video %s", video.pk)
        return HttpResponse("The cloud video preview is temporarily unavailable.", status=503)


@login_required
@require_POST
def rename_video(request, pk):
    video = owned_video(request, pk)
    title = request.POST.get("title", "").strip()
    if not title or len(title) > 150:
        messages.error(request, "Enter a title between 1 and 150 characters.")
    else:
        video.title = title
        video.save(update_fields=["title"])
        messages.success(request, "Video title updated.")
    return redirect("product_videos", pk=video.product_id)


@login_required
@require_POST
def delete_video(request, pk):
    video = owned_video(request, pk)
    product_id = video.product_id
    backend = video.storage_backend
    object_key = video.object_key

    try:
        with transaction.atomic():
            video.delete()
            transaction.on_commit(lambda: remove_stored_file(backend, object_key))
    except ProtectedError:
        messages.error(
            request,
            "This video is linked to a schedule or YouTube upload record and is kept in the library.",
        )
    else:
        messages.success(request, "Video removed from the library.")
    return redirect("product_videos", pk=product_id)
