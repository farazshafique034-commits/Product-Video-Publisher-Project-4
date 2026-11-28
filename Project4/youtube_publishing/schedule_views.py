from datetime import timedelta
from zoneinfo import ZoneInfo

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from catalog.models import ProductImage
from video_library.models import ProductVideo

from .models import ScheduledUpload, YouTubeConnection

PAKISTAN = ZoneInfo("Asia/Karachi")
State = ScheduledUpload.State


class ThumbnailChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, photo):
        return f"{photo.product.name} — Photo {photo.pk}"


class ScheduleForm(forms.Form):
    video = forms.ModelChoiceField(queryset=ProductVideo.objects.none())
    title = forms.CharField(max_length=100)
    description = forms.CharField(
        required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 3})
    )
    tags = forms.CharField(
        required=False, max_length=400, help_text="Separate tags with commas."
    )
    audience = forms.ChoiceField(
        label="Is this video made for kids?",
        choices=[("", "Choose an audience"), ("no", "No"), ("yes", "Yes")],
    )
    visibility = forms.ChoiceField(
        choices=ScheduledUpload.Visibility.choices,
        initial=ScheduledUpload.Visibility.PRIVATE,
    )
    thumbnail = ThumbnailChoiceField(
        queryset=ProductImage.objects.none(),
        required=False,
        empty_label="Use YouTube’s thumbnail",
        help_text="Choose a photo from the selected video’s product.",
    )
    run_at = forms.DateTimeField(
        label="Upload at (Pakistan time)",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}
        ),
    )

    def __init__(self, *args, owner, job=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["video"].queryset = ProductVideo.objects.filter(product__owner=owner)
        self.fields["thumbnail"].queryset = ProductImage.objects.filter(
            product__owner=owner, content_type__in=["image/jpeg", "image/png"],
        ).select_related("product").order_by("product__name", "pk")
        if job:
            self.fields["video"].disabled = True
            self.initial.update({
                "video": job.video_id,
                "title": job.title,
                "description": job.description,
                "visibility": job.visibility,
                "thumbnail": job.thumbnail_id,
                "tags": ", ".join(job.tags),
                "audience": "yes" if job.made_for_kids else "no",
                "run_at": (
                    job.run_at if job.state == State.SCHEDULED
                    else timezone.now() + timedelta(minutes=3)
                ),
            })
        else:
            self.initial["run_at"] = timezone.now() + timedelta(minutes=3)

    def clean(self):
        data = super().clean()
        video = data.get("video")
        thumbnail = data.get("thumbnail")
        if video and thumbnail and thumbnail.product_id != video.product_id:
            self.add_error("thumbnail", "Choose a photo from this video’s product.")
        return data

    def clean_run_at(self):
        run_at = self.cleaned_data["run_at"]
        if run_at <= timezone.now():
            raise forms.ValidationError("Choose a time in the future.")
        return run_at

    def clean_tags(self):
        return list(dict.fromkeys(
            tag.strip() for tag in self.cleaned_data["tags"].split(",") if tag.strip()
        ))


def owned_jobs(user):
    return ScheduledUpload.objects.filter(video__product__owner=user)


@login_required
@require_safe
def schedule_list(request):
    jobs = owned_jobs(request.user)
    counts = {
        row["state"]: row["total"]
        for row in jobs.order_by().values("state").annotate(total=Count("pk"))
    }
    return render(request, "youtube_publishing/schedule_list.html", {
        "jobs": jobs.select_related("video"),
        "status_counts": [(label, counts.get(value, 0)) for value, label in State.choices],
        "connected": YouTubeConnection.objects.filter(owner=request.user).exists(),
    })


@login_required
@require_http_methods(["GET", "POST"])
def schedule_form(request, pk=None):
    job = get_object_or_404(owned_jobs(request.user), pk=pk) if pk is not None else None
    connection = YouTubeConnection.objects.filter(owner=request.user).first()
    if connection is None:
        messages.error(request, "Connect your YouTube channel first.")
        return redirect("youtube_studio")

    if job is not None:
        if job.state not in (State.SCHEDULED, State.FAILED):
            messages.error(request, "This job can no longer be edited.")
            return redirect("schedule_list")

    with timezone.override(PAKISTAN):
        data = request.POST if request.method == "POST" else None
        form = ScheduleForm(data, owner=request.user, job=job)
        if request.method == "POST" and form.is_valid():
            fields = form.cleaned_data.copy()
            fields["made_for_kids"] = fields.pop("audience") == "yes"
            fields["channel_id"] = connection.channel_id
            fields["state"] = State.SCHEDULED
            fields["detail"] = ""

            try:
                if job is None:
                    ScheduledUpload.objects.create(**fields)
                else:
                    updated = owned_jobs(request.user).filter(
                        pk=job.pk, state=job.state,
                    ).update(**fields)
                    if not updated:
                        messages.error(request, "The job changed while you were editing it.")
                        return redirect("schedule_list")
            except IntegrityError:
                form.add_error("video", "This video already has an active job or one awaiting review.")
            else:
                messages.success(request, "YouTube upload scheduled.")
                return redirect("schedule_list")

        return render(request, "youtube_publishing/schedule_form.html", {"form": form, "job": job})


@login_required
@require_POST
def cancel_schedule(request, pk):
    changed = owned_jobs(request.user).filter(pk=pk, state=State.SCHEDULED).update(
        state=State.CANCELLED, detail=""
    )
    if changed:
        messages.success(request, "Schedule cancelled.")
    return redirect("schedule_list")


@login_required
@require_POST
def delete_schedule(request, pk):
    owned_jobs(request.user).filter(pk=pk, state=State.CANCELLED).delete()
    return redirect("schedule_list")
