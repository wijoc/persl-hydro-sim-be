FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Install dependencies first for Docker layer caching
COPY requirements.txt .
RUN pip install -r requirements.txt

# Run as an unprivileged user
RUN useradd --system --no-create-home --uid 10001 app

# COPY the application code into the image (filtered by .dockerignore). This image is immutable.
COPY --chown=app:app . .

USER app

EXPOSE 8000

# Run the standard production server without reloading
CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8000"]
