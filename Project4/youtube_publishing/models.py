from django.conf import settings
from django.db import models


class YouTubeConnection(models.Model):
    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    channel_id = models.CharField(max_length=100)
    channel_title = models.CharField(max_length=200)
    encrypted_token = models.TextField(editable=False)


class PrivateUpload(models.Model):
    video = models.OneToOneField("video_library.ProductVideo", on_delete=models.PROTECT)
    channel_id = models.CharField(max_length=100)
    state = models.CharField(max_length=16, default="uploading")
    youtube_id = models.CharField(max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ScheduledUpload(models.Model):
    class State(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        UPLOADING = "uploading", "Uploading"
        UPLOADED = "uploaded", "Uploaded"
        FAILED = "failed", "Failed before upload"
        REVIEW = "review", "Check YouTube Studio"
        CANCELLED = "cancelled", "Cancelled"

    video = models.ForeignKey("video_library.ProductVideo", on_delete=models.PROTECT)
    channel_id = models.CharField(max_length=100)
    title = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    tags = models.JSONField(default=list, blank=True)
    made_for_kids = models.BooleanField()

    class Visibility(models.TextChoices):
        PRIVATE = "private", "Private"
        UNLISTED = "unlisted", "Unlisted"
        PUBLIC = "public", "Public"

    visibility = models.CharField(
        max_length=8, choices=Visibility.choices, default=Visibility.PRIVATE,
    )
    reported_visibility = models.CharField(
        max_length=8, choices=Visibility.choices, blank=True,
    )
    thumbnail = models.ForeignKey(
        "catalog.ProductImage", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="+",
    )
    run_at = models.DateTimeField()
    state = models.CharField(max_length=16, choices=State.choices, default=State.SCHEDULED)
    youtube_id = models.CharField(max_length=11, blank=True)
    detail = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ["-run_at", "-pk"]
        indexes = [models.Index(fields=["state", "run_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["video"],
                condition=models.Q(state__in=["scheduled", "uploading", "review"]),
                name="one_unresolved_schedule_per_video",
            ),
        ]

    @property
    def youtube_url(self):
        return f"https://www.youtube.com/watch?v={self.youtube_id}" if self.youtube_id else ""
