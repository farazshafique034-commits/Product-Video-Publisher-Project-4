from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Product

from .models import ProductVideo
from .storage import VideoStorageError


@override_settings(VIDEO_STORAGE_BACKEND="r2")
class VideoUploadTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.owner = user_model.objects.create_user(username="video_owner")
        cls.other = user_model.objects.create_user(username="video_other")
        cls.product = Product.objects.create(
            owner=cls.owner,
            name="Reading Lamp",
            description="Adjustable LED desk lamp.",
        )

    def setUp(self):
        self.url = reverse("product_videos", args=[self.product.pk])
        self.client.force_login(self.owner)

    def upload_data(self):
        return {
            "title": "Reading Lamp Demo",
            "video": SimpleUploadedFile(
                "example.mp4",
                b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42",
                content_type="video/mp4",
            ),
        }

    @patch("video_library.views.upload_video")
    def test_upload_saves_video_record(self, upload):
        response = self.client.post(self.url, self.upload_data())
        self.assertRedirects(response, self.url)
        video = ProductVideo.objects.get(product=self.product)
        self.assertEqual(video.title, "Reading Lamp Demo")
        self.assertEqual(upload.call_args.args[0], video.object_key)
        self.assertContains(self.client.get(self.url), video.title)

    @patch("video_library.views.upload_video", side_effect=VideoStorageError("Storage unavailable."))
    def test_storage_failure_keeps_video_out_of_library(self, upload):
        response = self.client.post(self.url, self.upload_data())
        self.assertContains(response, "Storage unavailable.")
        self.assertFalse(ProductVideo.objects.exists())

    @patch("video_library.views.upload_video")
    def test_other_user_cannot_open_or_upload_to_library(self, upload):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url, self.upload_data()).status_code, 404)
        upload.assert_not_called()
