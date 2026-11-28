from uuid import uuid4

from django.db import models

from catalog.models import Product


class ProductVideo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="videos",
    )
    title = models.CharField(max_length=150)
    object_key = models.CharField(max_length=255, unique=True, editable=False)
    storage_backend = models.CharField(
        max_length=8,
        choices=[("local", "Local"), ("r2", "Cloudflare R2")],
        default="r2",
        editable=False,
    )
    size_bytes = models.PositiveBigIntegerField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at", "-pk"]

    def __str__(self):
        return self.title
