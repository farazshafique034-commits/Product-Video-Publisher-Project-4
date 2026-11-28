from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path
from django.views.generic import TemplateView

from catalog.image_views import product_image_file, product_images

from catalog.campaign_insights import campaign_insights
from catalog.views import (
    ProductCreateView,
    ProductListView,
    ProductUpdateView,
    SignUpView,
)

urlpatterns = [
    path("insights/", campaign_insights, name="campaign_insights"),
    path("products/", include("video_library.urls")),
    path("youtube/", include("youtube_publishing.urls")),
    path("schedule/", include("youtube_publishing.schedule_urls")),
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
    path("accounts/signup/", SignUpView.as_view(), name="signup"),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("products/", ProductListView.as_view(), name="product_list"),
    path("products/new/", ProductCreateView.as_view(), name="product_create"),
    path("products/<int:pk>/images/", product_images, name="product_images"),
    path("product-images/<int:pk>/", product_image_file, name="product_image_file"),
    path("products/<int:pk>/edit/", ProductUpdateView.as_view(), name="product_edit"),
]
