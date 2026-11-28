from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Product

from .importing import SAMPLE_VIDEO_URL, VideoImportError
from .playback import local_video_storage


@override_settings(
    VIDEO_STORAGE_BACKEND="local",
    VIDEO_IMPORT_ALLOWED_HOSTS={"interactive-examples.mdn.mozilla.net"},
)
class VideoImportTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(VIDEO_LOCAL_ROOT=directory))
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(username="import_owner")
        self.product = Product.objects.create(
            owner=self.owner, name="Lamp", description="Desk lamp."
        )
        self.client.force_login(self.owner)
        self.url = reverse("import_product_video", args=[self.product.pk])
        self.data = {"title": "Linked demo", "source_url": SAMPLE_VIDEO_URL}

    @patch("video_library.views.download_video")
    def test_import_saves_a_private_copy(self, download):
        download.return_value = SimpleUploadedFile(
            "imported.mp4",
            b"\x00\x00\x00\x18ftypisom\x00\x00\x00\x00isommp42",
            content_type="video/mp4",
        )
        response = self.client.post(self.url, self.data)
        self.assertRedirects(response, reverse("product_videos", args=[self.product.pk]))
        video = self.product.videos.get()
        self.assertEqual(video.title, "Linked demo")
        self.assertTrue(local_video_storage().exists(video.object_key))
        download.assert_called_once_with(SAMPLE_VIDEO_URL)

    @patch("video_library.views.download_video")
    def test_unapproved_source_is_rejected_before_download(self, download):
        response = self.client.post(self.url, {
            **self.data,
            "source_url": "https://example.com/demo.mp4",
        })
        self.assertContains(response, "approved source")
        download.assert_not_called()

    @patch("video_library.views.download_video", side_effect=VideoImportError("Source unavailable."))
    def test_download_error_does_not_create_a_video(self, download):
        response = self.client.post(self.url, self.data)
        self.assertContains(response, "Source unavailable.")
        self.assertFalse(self.product.videos.exists())

    @patch("video_library.views.download_video")
    def test_other_account_cannot_import_for_this_product(self, download):
        other = get_user_model().objects.create_user(username="import_other")
        self.client.force_login(other)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 404)
        download.assert_not_called()
