from django.urls import path

from . import views


urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("manage/", views.manage_data, name="manage_data"),
    path("api/assistant/", views.assistant_api, name="assistant_api"),
]
