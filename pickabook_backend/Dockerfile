# Dockerfile for backend Django app (production)
FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# system deps for pillow/opencv if needed (minimal)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libjpeg-dev \
    zlib1g-dev \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# copy and install python deps
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --upgrade pip
RUN pip install -r /app/requirements.txt

# copy project
COPY backend /app

# collectstatic (will run during container start in entrypoint if needed)
ENV DJANGO_SETTINGS_MODULE=pickabook_backend.settings_prod

# Expose port gunicorn will listen on
EXPOSE 8000

# Start with gunicorn
CMD ["gunicorn", "pickabook_backend.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3"]