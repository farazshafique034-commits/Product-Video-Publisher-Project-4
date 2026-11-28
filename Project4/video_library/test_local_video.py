from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from catalog.models import Product

from .models import ProductVideo
from .playback import local_video_storage

MP4_HEADER = b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42"


class LocalVideoTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(VIDEO_STORAGE_BACKEND="local", VIDEO_LOCAL_ROOT=directory))
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="local_owner")
        self.other = user_model.objects.create_user(username="local_other")
        self.product = Product.objects.create(owner=self.owner, name="Lamp", description="Desk lamp")
        self.client.force_login(self.owner)
        self.library_url = reverse("product_videos", args=[self.product.pk])
        response = self.client.post(self.library_url, {
            "title": "Lamp demo",
            "video": SimpleUploadedFile("lamp.mp4", MP4_HEADER, content_type="video/mp4"),
        })
        self.assertRedirects(response, self.library_url)
        self.video = ProductVideo.objects.get(product=self.product)
        self.preview_url = reverse("preview_video", args=[self.video.pk])

    def test_local_upload_and_partial_playback(self):
        self.assertEqual(self.video.storage_backend, "local")
        self.assertTrue(local_video_storage().exists(self.video.object_key))

        response = self.client.get(self.preview_url, HTTP_RANGE="bytes=4-7")
        try:
            self.assertEqual(response.status_code, 206)
            self.assertEqual(response["Content-Range"], f"bytes 4-7/{len(MP4_HEADER)}")
            self.assertEqual(b"".join(response.streaming_content), b"ftyp")
            self.assertIn("no-store", response["Cache-Control"])
        finally:
            response.close()

    def test_other_account_cannot_preview_or_manage_video(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.preview_url).status_code, 404)
        rename_url = reverse("rename_video", args=[self.video.pk])
        delete_url = reverse("delete_video", args=[self.video.pk])
        self.assertEqual(self.client.post(rename_url, {"title": "Changed"}).status_code, 404)
        self.assertEqual(self.client.post(delete_url).status_code, 404)

    def test_owner_can_rename_and_remove_video(self):
        rename_url = reverse("rename_video", args=[self.video.pk])
        response = self.client.post(rename_url, {"title": "Updated lamp demo"})
        self.assertRedirects(response, self.library_url)
        self.video.refresh_from_db()
        self.assertEqual(self.video.title, "Updated lamp demo")

        delete_url = reverse("delete_video", args=[self.video.pk])
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(delete_url)
        self.assertRedirects(response, self.library_url)
        self.assertFalse(ProductVideo.objects.filter(pk=self.video.pk).exists())
        self.assertFalse(local_video_storage().exists(self.video.object_key))
