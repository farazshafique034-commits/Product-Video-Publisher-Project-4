from django import forms
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .models import Product, ProductImage

MAX_IMAGES_PER_UPLOAD = 6
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 24_000_000
ALLOWED_IMAGE_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleImageInput(attrs={"accept": "image/jpeg,image/png,image/webp"})

    def clean(self, data, initial=None):
        files = data if isinstance(data, (list, tuple)) else [data] if data else []
        if not files:
            raise forms.ValidationError("Choose at least one image.")
        if len(files) > MAX_IMAGES_PER_UPLOAD:
            raise forms.ValidationError("Choose up to six images per upload.")

        images = []
        for file in files:
            if file.size > MAX_IMAGE_BYTES:
                raise forms.ValidationError("Each image must be 5 MB or smaller.")

            image = super().clean(file, initial)
            if image.image.format not in ALLOWED_IMAGE_TYPES:
                raise forms.ValidationError("Use JPEG, PNG, or WebP images.")
            if image.image.width * image.image.height > MAX_IMAGE_PIXELS:
                raise forms.ValidationError("Each image must be 24 megapixels or smaller.")
            images.append(image)

        return images


class ProductImageForm(forms.Form):
    images = MultipleImageField(
        label="Select photos",
        help_text="JPEG, PNG, or WebP. Up to six at a time. Maximum 5 MB and 24 megapixels per photo.",
    )


@login_required
@require_http_methods(["GET", "POST"])
def product_images(request, pk):
    product = get_object_or_404(Product, pk=pk, owner=request.user)
    form = ProductImageForm()

    if request.method == "POST":
        form = ProductImageForm(request.POST, request.FILES)
        if form.is_valid():
            saved_files = []
            try:
                with transaction.atomic():
                    for upload in form.cleaned_data["images"]:
                        photo = ProductImage(
                            product=product,
                            content_type=ALLOWED_IMAGE_TYPES[upload.image.format],
                        )
                        photo.file.save(upload.name, upload, save=False)
                        saved_files.append((photo.file.storage, photo.file.name))
                        photo.save()
            except Exception:
                for storage, name in saved_files:
                    storage.delete(name)
                raise
            return redirect("product_images", pk=product.pk)

    return render(request, "catalog/product_images.html", {
        "product": product,
        "form": form,
        "photos": product.images.all(),
    })


@login_required
@require_safe
@never_cache
def product_image_file(request, pk):
    image = get_object_or_404(ProductImage, pk=pk, product__owner=request.user)
    try:
        source = image.file.open("rb")
    except FileNotFoundError as error:
        raise Http404("Image file unavailable.") from error

    return FileResponse(source, content_type=image.content_type)
