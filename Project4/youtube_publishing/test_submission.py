from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Product
from video_library.models import ProductVideo

from .models import ScheduledUpload


class SubmissionTests(TestCase):
    def setUp(self):
        owner = get_user_model().objects.create_user(username="submission_owner")
        self.client.force_login(owner)
        product = Product.objects.create(owner=owner, name="Lamp", description="Desk lamp.")
        self.video = ProductVideo.objects.create(
            product=product, title="Lamp Demo", object_key="demo.mp4", size_bytes=20,
        )
        ScheduledUpload.objects.create(
            video=self.video, channel_id="channel", title="Demo schedule",
            made_for_kids=False, run_at=timezone.now() + timedelta(minutes=10),
        )

    def test_dashboard_counts_schedules(self):
        response = self.client.get(reverse("schedule_list"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(("Scheduled", 1), response.context["status_counts"])

    @patch("video_library.views.remove_stored_file")
    def test_video_linked_to_schedule_cannot_be_deleted(self, remove_file):
        response = self.client.post(reverse("delete_video", args=[self.video.pk]), follow=True)
        self.assertContains(response, "linked to a schedule or YouTube upload record")
        self.assertTrue(ProductVideo.objects.filter(pk=self.video.pk).exists())
        remove_file.assert_not_called()
