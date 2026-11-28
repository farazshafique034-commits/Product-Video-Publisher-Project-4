from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Product
from video_library.models import ProductVideo

from .models import ScheduledUpload, YouTubeConnection
from .scheduled_worker import run_due_upload


class ScheduleTests(TestCase):
    def setUp(self):
        users = get_user_model()
        self.owner = users.objects.create_user(username="schedule_owner")
        self.other = users.objects.create_user(username="schedule_other")
        product = Product.objects.create(owner=self.owner, name="Lamp", description="Demo")
        video = ProductVideo.objects.create(
            product=product, title="Lamp Demo", object_key="test.mp4", size_bytes=20,
        )
        YouTubeConnection.objects.create(
            owner=self.owner, channel_id="channel", channel_title="Demo",
            encrypted_token="test-only",
        )
        self.job = ScheduledUpload.objects.create(
            video=video, title="Lamp Demo", channel_id="channel",
            made_for_kids=False, run_at=timezone.now() - timedelta(seconds=1),
        )

    @patch("youtube_publishing.scheduled_worker.youtube_session")
    def test_due_job_uploads_once_and_stays_private(self, session):
        client, video_file = session.return_value = (session.client, session.video_file)
        client.channels.return_value.list.return_value.execute.return_value = {
            "items": [{"id": "channel"}],
        }
        video_file.return_value.__enter__.return_value = "test.mp4"
        insert = client.videos.return_value.insert
        insert.return_value.next_chunk.return_value = (None, {"id": "abc123XYZ_0"})
        with patch("youtube_publishing.scheduled_worker.MediaFileUpload"):
            self.assertTrue(run_due_upload())
            self.assertFalse(run_due_upload())
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, ScheduledUpload.State.UPLOADED)
        self.assertEqual(self.job.youtube_id, "abc123XYZ_0")
        self.assertEqual(insert.call_args.kwargs["body"]["status"]["privacyStatus"], "private")
        insert.assert_called_once()

    @patch("youtube_publishing.scheduled_worker.youtube_session")
    def test_cancelled_job_never_runs(self, session):
        self.client.force_login(self.owner)
        self.client.post(reverse("schedule_cancel", args=[self.job.pk]))
        self.assertFalse(run_due_upload())
        session.assert_not_called()
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, ScheduledUpload.State.CANCELLED)

    def test_other_account_cannot_edit_or_cancel_job(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("schedule_edit", args=[self.job.pk])).status_code, 404)
        self.client.post(reverse("schedule_cancel", args=[self.job.pk]))
        self.job.refresh_from_db()
        self.assertEqual(self.job.state, ScheduledUpload.State.SCHEDULED)
