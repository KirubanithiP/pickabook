from django.urls import path
from .views import UploadPhotoView, JobDetailView, api_root

urlpatterns = [
    path("", api_root, name="api-root"),
    path("upload/", UploadPhotoView.as_view(), name="upload"),
    path("jobs/<int:pk>/", JobDetailView.as_view(), name="job-detail"),
]