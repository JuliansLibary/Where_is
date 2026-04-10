FROM python:3.11-slim

# System deps for audio processing and torch
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    git \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy and install Python requirements first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir setuptools && \
    pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy service source
COPY service/ ./service/

# Expose port
EXPOSE 8001

# Run the FastAPI application
CMD ["uvicorn", "service.main:app", "--host", "0.0.0.0", "--port", "8001"]
