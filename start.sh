#!/usr/bin/env bash
# ============================================================
#  Where_is – Lokaler Start (Linux / macOS)
# ============================================================
set -e

echo ""
echo " =============================================="
echo "  Where_is / Jarvis  –  Lokaler Start"
echo " =============================================="
echo ""

# ── 1. .env anlegen ────────────────────────────────────────
if [ ! -f .env ]; then
    echo "[1/5] Erstelle .env aus .env.example ..."
    cp .env.example .env
    echo "      Bitte .env anpassen und nochmal starten."
    exit 1
fi
echo "[1/5] .env vorhanden."

# ── 2. Docker-Services ─────────────────────────────────────
echo "[2/5] Starte Docker-Services ..."
docker compose up -d db backend voice frontend

# ── 3. Warten auf Backend ───────────────────────────────────
echo "[3/5] Warte auf Backend ..."
for i in $(seq 1 30); do
    if curl -sf http://localhost:8000/health >/dev/null 2>&1; then
        echo "      Backend bereit."
        break
    fi
    sleep 2
    if [ $i -eq 30 ]; then
        echo "FEHLER: Backend nicht erreichbar."
        docker compose logs backend
        exit 1
    fi
done

# ── 4. Python-Umgebung ──────────────────────────────────────
echo "[4/5] Pruefe Python-Umgebung ..."
python3 --version >/dev/null 2>&1 || { echo "FEHLER: Python 3 nicht gefunden."; exit 1; }

if [ ! -d vision/venv ]; then
    echo "      Erstelle vision/venv ..."
    python3 -m venv vision/venv
fi
vision/venv/bin/pip install -r vision/requirements.txt --quiet

# ── 5. Vision-Pipeline starten ─────────────────────────────
echo "[5/5] Starte Vision-Pipeline mit Webcam ..."
echo ""
echo " -----------------------------------------------"
echo "  Frontend:  http://localhost:3000"
echo "  API Docs:  http://localhost:8000/api/v1/docs"
echo "  Voice:     http://localhost:8001"
echo " -----------------------------------------------"
echo ""

export BACKEND_URL="http://localhost:8000/api/v1"
export CAMERA_ID="00000000-0000-0000-0000-000000000001"
export WEBCAM_MODE="true"
export WEBCAM_DEVICE_ID="0"
export MOCK_MODE="false"
export DETECTION_CONFIDENCE="0.45"

cd vision
../vision/venv/bin/python pipeline/main.py
