from rest_framework import serializers
from .models import PhotoJob
from PIL import Image

class PhotoJobSerializer(serializers.ModelSerializer):
    class Meta:
        model = PhotoJob
        fields = ["id", "original", "result", "status", "created_at", "updated_at"]
        read_only_fields = ["id", "result", "status", "created_at", "updated_at"]

    def validate_original(self, value):
        try:
            img = Image.open(value)
            img.verify()
        except Exception:
            raise serializers.ValidationError("Upload a valid, non-corrupted image file (jpeg/png/webp).")
        return value