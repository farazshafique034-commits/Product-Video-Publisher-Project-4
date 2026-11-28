from django.urls import path

from . import schedule_views as views

urlpatterns = [
    path("", views.schedule_list, name="schedule_list"),
    path("new/", views.schedule_form, name="schedule_new"),
    path("<int:pk>/edit/", views.schedule_form, name="schedule_edit"),
    path("<int:pk>/cancel/", views.cancel_schedule, name="schedule_cancel"),
    path("<int:pk>/delete/", views.delete_schedule, name="schedule_delete"),
]
