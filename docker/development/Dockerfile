FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# WeasyPrint (pdf report) needs pango; DejaVu is the report font
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Install dependencies first for Docker layer caching
COPY requirements.txt .
RUN pip install -r requirements.txt

# Notice we DO NOT copy the application code here.
# We will mount it via docker-compose.development.yaml so you get live-reloading as you type.

EXPOSE 8080

# Run with --reload for development
CMD ["fastapi", "dev", "app/main.py", "--host", "0.0.0.0", "--port", "8080"]
