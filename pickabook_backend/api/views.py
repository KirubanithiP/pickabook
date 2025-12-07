import os
from rest_framework import generics
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.conf import settings

from .models import PhotoJob
from .serializers import PhotoJobSerializer
from .ai_pipeline import process_photo_sync

class UploadPhotoView(generics.CreateAPIView):
    serializer_class = PhotoJobSerializer

    def perform_create(self, serializer):
        job = serializer.save(status="queued")
        job.status = "processing"
        job.save()
        try:
            result_abs = process_photo_sync(job.original.path, job.id)
            media_root = os.path.abspath(settings.MEDIA_ROOT)
            rel = os.path.relpath(result_abs, media_root)
            job.result.name = rel.replace("\\", "/")
            job.status = "done"
            job.save()
        except Exception as e:
            job.status = "failed"
            job.save()
            # Re-raise so dev server prints stack trace — in production handle gracefully
            raise

class JobDetailView(generics.RetrieveAPIView):
    queryset = PhotoJob.objects.all()
    serializer_class = PhotoJobSerializer

@api_view(["GET"])
def api_root(request, format=None):
    upload_url = request.build_absolute_uri("upload/")
    jobs_template = request.build_absolute_uri("jobs/{id}/")
    return Response({
        "message": "Pickabook API root",
        "upload (POST image)": upload_url,
        "job_detail_template (replace {id})": jobs_template,
    })