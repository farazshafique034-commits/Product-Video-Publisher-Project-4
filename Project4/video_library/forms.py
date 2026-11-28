from django import forms

MAX_VIDEO_BYTES = 50 * 1024 * 1024


class VideoUploadForm(forms.Form):
    title = forms.CharField(max_length=150, label="Video title")
    video = forms.FileField(
        label="MP4 video",
        help_text="Choose a finished MP4 file up to 50 MB.",
        widget=forms.FileInput(attrs={"accept": ".mp4,video/mp4"}),
    )

    def clean_video(self):
        video = self.cleaned_data["video"]
        if video.size > MAX_VIDEO_BYTES:
            raise forms.ValidationError("Choose a video that is 50 MB or smaller.")

        header = video.read(16)
        video.seek(0)
        if (
            not video.name.lower().endswith(".mp4")
            or len(header) < 16
            or header[4:8] != b"ftyp"
        ):
            raise forms.ValidationError("Choose a valid MP4 export.")
        return video
