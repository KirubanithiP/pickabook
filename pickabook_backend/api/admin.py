from django.contrib import admin
from .models import PhotoJob

@admin.register(PhotoJob)
class PhotoJobAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "created_at", "updated_at")
    readonly_fields = ("created_at", "updated_at")
    search_fields = ("status",)