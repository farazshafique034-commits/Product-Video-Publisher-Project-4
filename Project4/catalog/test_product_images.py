from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Product


def make_image(filename):
    buffer = BytesIO()
    Image.new("RGB", (16, 16), color="navy").save(buffer, format="PNG")
    return SimpleUploadedFile(filename, buffer.getvalue(), content_type="image/png")


class ProductImageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.owner = user_model.objects.create_user(username="photo_owner")
        cls.other = user_model.objects.create_user(username="photo_other")
        cls.product = Product.objects.create(
            owner=cls.owner, name="Desk Lamp", description="Adjustable lamp."
        )

    def setUp(self):
        media = self.enterContext(TemporaryDirectory())
        self.enterContext(self.settings(MEDIA_ROOT=media))
        self.client.force_login(self.owner)
        self.gallery_url = reverse("product_images", args=[self.product.pk])

    def test_owner_can_upload_and_view_multiple_images(self):
        response = self.client.post(
            self.gallery_url,
            {"images": [make_image("front.png"), make_image("side.png")]},
        )
        self.assertRedirects(response, self.gallery_url)
        self.assertEqual(self.product.images.count(), 2)

        for photo in self.product.images.all():
            image_url = reverse("product_image_file", args=[photo.pk])
            self.assertContains(self.client.get(self.gallery_url), image_url)
            response = self.client.get(image_url)
            try:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["Content-Type"], "image/png")
                self.assertIn("no-store", response.headers["Cache-Control"])
                self.assertTrue(b"".join(response.streaming_content).startswith(b"\x89PNG"))
            finally:
                response.close()

    def test_other_user_cannot_access_gallery_or_image(self):
        self.client.post(self.gallery_url, {"images": make_image("front.png")})
        photo = self.product.images.get()
        self.client.force_login(self.other)

        self.assertEqual(self.client.get(self.gallery_url).status_code, 404)
        response = self.client.post(self.gallery_url, {"images": make_image("side.png")})
        self.assertEqual(response.status_code, 404)
        image_url = reverse("product_image_file", args=[photo.pk])
        self.assertEqual(self.client.get(image_url).status_code, 404)
        self.assertEqual(self.product.images.count(), 1)

    def test_invalid_image_rejects_the_entire_batch(self):
        invalid = SimpleUploadedFile("fake.png", b"not an image", content_type="image/png")
        response = self.client.post(
            self.gallery_url,
            {"images": [make_image("front.png"), invalid]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(self.product.images.count(), 0)
