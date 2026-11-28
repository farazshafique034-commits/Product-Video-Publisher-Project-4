from django.urls import path

from .views import delete_video, import_product_video, preview_video, product_videos, rename_video

urlpatterns = [
    path("<int:pk>/videos/", product_videos, name="product_videos"),
    path("<int:pk>/videos/import/", import_product_video, name="import_product_video"),
    path("videos/<uuid:pk>/preview/", preview_video, name="preview_video"),
    path("videos/<uuid:pk>/rename/", rename_video, name="rename_video"),
    path("videos/<uuid:pk>/delete/", delete_video, name="delete_video"),
]
