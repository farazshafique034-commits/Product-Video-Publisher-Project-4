from django.urls import path
from . import views

urlpatterns = [
    path("", views.studio, name="youtube_studio"),
    path("connect/", views.connect, name="youtube_connect"),
    path("callback/", views.callback, name="youtube_callback"),
    path("upload/", views.upload, name="youtube_private_upload"),
]
