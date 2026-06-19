FROM python:3.14-slim

WORKDIR /app

# Install dependencies first for Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Notice we DO NOT copy the application code here.
# We will mount it via compose.dev.yaml so you get live-reloading as you type.

EXPOSE 9000

# Run with --reload for development
CMD ["fastapi", "dev", "app/main.py", "--host", "0.0.0.0", "--port", "9000"]