# ============================================================================
# Where_is – Vision Pipeline
# ============================================================================
#
# Build (CPU, default):
#   docker build -t whereis-vision .
#
# Build (GPU – uncomment the CUDA base image and the GPU torch lines below):
#   docker build --build-arg BASE_IMAGE=pytorch/pytorch:2.3.1-cuda12.1-cudnn8-runtime \
#                -t whereis-vision:gpu .
#
# Run:
#   docker run --rm \
#     -e CAMERA_ID=<uuid> \
#     -e RTSP_URL=rtsp://camera/stream \
#     -e BACKEND_URL=http://backend:8000/api/v1 \
#     whereis-vision
#
# Run in mock mode (no real camera needed):
#   docker run --rm \
#     -e CAMERA_ID=00000000-0000-0000-0000-000000000001 \
#     -e MOCK_MODE=true \
#     whereis-vision
# ============================================================================

ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}

# ---- System dependencies ------------------------------------------------
# libgl1 / libglib2.0 are required by OpenCV headless on Debian/Ubuntu slim.
# ffmpeg enables RTSP decoding via cv2.VideoCapture with CAP_FFMPEG.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libsm6 \
        libxext6 \
        libxrender-dev \
        ffmpeg \
        curl \
    && rm -rf /var/lib/apt/lists/*

# ---- Working directory --------------------------------------------------
WORKDIR /app

# ---- Python dependencies ------------------------------------------------
COPY requirements.txt .

# CPU-only PyTorch (smaller image).
# Comment these two lines and uncomment the GPU block below for CUDA support.
RUN pip install --no-cache-dir \
        torch==2.3.1+cpu \
        torchvision==0.18.1+cpu \
        --index-url https://download.pytorch.org/whl/cpu

# GPU PyTorch – uncomment and set BASE_IMAGE to a CUDA image to enable:
# RUN pip install --no-cache-dir \
#         torch==2.3.1 \
#         torchvision==0.18.1 \
#         --index-url https://download.pytorch.org/whl/cu121

# Install remaining dependencies (torch/torchvision already satisfied above)
RUN pip install --no-cache-dir -r requirements.txt

# ---- Application source -------------------------------------------------
COPY pipeline/ ./pipeline/

# Pre-download the default YOLO model weights so the container starts faster.
# Pass --build-arg YOLO_MODEL=yolov8s.pt etc. to change the variant.
ARG YOLO_MODEL=yolov8n.pt
RUN python - <<'PYEOF'
import os, sys
model_name = os.environ.get("YOLO_MODEL", "yolov8n.pt")
try:
    from ultralytics import YOLO
    YOLO(model_name)
    print(f"Pre-downloaded YOLO weights: {model_name}")
except Exception as exc:
    print(f"WARNING: Could not pre-download YOLO weights ({exc}); "
          "will download at container startup.", file=sys.stderr)
PYEOF

# Pre-download CLIP model weights.
ARG CLIP_MODEL=openai/clip-vit-base-patch32
RUN python - <<'PYEOF'
import os, sys
model_name = os.environ.get("CLIP_MODEL", "openai/clip-vit-base-patch32")
try:
    from transformers import CLIPModel, CLIPProcessor
    CLIPProcessor.from_pretrained(model_name)
    CLIPModel.from_pretrained(model_name)
    print(f"Pre-downloaded CLIP model: {model_name}")
except Exception as exc:
    print(f"WARNING: Could not pre-download CLIP model ({exc}); "
          "will download at container startup.", file=sys.stderr)
PYEOF

# ---- Runtime configuration ----------------------------------------------
# All settings can be overridden via environment variables at run-time.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    BACKEND_URL=http://backend:8000/api/v1 \
    FRAME_SKIP=2 \
    DETECTION_CONFIDENCE=0.5 \
    YOLO_MODEL=yolov8n.pt \
    CLIP_MODEL=openai/clip-vit-base-patch32 \
    MAX_DISAPPEARED_FRAMES=30 \
    ROOM_WIDTH_M=5.0 \
    ROOM_HEIGHT_M=4.0 \
    MOCK_MODE=false

# CAMERA_ID and RTSP_URL are intentionally left unset here – they MUST be
# provided at docker run time (or via docker-compose environment).

# ---- Health check -------------------------------------------------------
# The pipeline writes a "heartbeat" log line every 30 s; we verify the
# process is alive by checking it responds to SIGCONT (no-op signal).
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
    CMD kill -0 1 || exit 1

# ---- Entrypoint ---------------------------------------------------------
# Run the pipeline as a non-root user for better security posture.
RUN useradd --no-create-home --shell /bin/false visionuser
USER visionuser

CMD ["python", "-m", "pipeline.main"]
