FROM python:3.14-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# COPY the application code into the image. This image is immutable.
COPY . .

EXPOSE 8000

# Run the standard production server without reloading
CMD ["fastapi", "run", "main.py", "--host", "0.0.0.0", "--port", "8000"]