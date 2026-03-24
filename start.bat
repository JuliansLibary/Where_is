@echo off
REM ============================================================
REM  Where_is – Lokaler Start (Windows)
REM  Startet DB + Backend + Voice + Frontend in Docker,
REM  Vision-Pipeline laeuft lokal mit Webcam.
REM ============================================================

echo.
echo  ==============================================
echo   Where_is / Jarvis  –  Lokaler Start
echo  ==============================================
echo.

REM ── 1. .env anlegen falls nicht vorhanden ──────────────────
if not exist .env (
    echo [1/5] Erstelle .env aus .env.example ...
    copy .env.example .env
    echo      Bitte .env anpassen (Passwoerter etc.) und nochmal starten.
    pause
    exit /b 1
) else (
    echo [1/5] .env vorhanden.
)

REM ── 2. Docker-Services starten ─────────────────────────────
echo [2/5] Starte Docker-Services (db, backend, voice, frontend) ...
docker compose up -d db backend voice frontend
if %ERRORLEVEL% NEQ 0 (
    echo FEHLER: Docker Compose fehlgeschlagen. Ist Docker Desktop gestartet?
    pause
    exit /b 1
)

REM ── 3. Auf Backend warten ──────────────────────────────────
echo [3/5] Warte auf Backend ...
set /a attempts=0
:wait_loop
    set /a attempts+=1
    if %attempts% GTR 30 (
        echo FEHLER: Backend nicht erreichbar nach 30 Versuchen.
        echo Logs anzeigen: docker compose logs backend
        pause
        exit /b 1
    )
    curl -s http://localhost:8000/health >nul 2>&1
    if %ERRORLEVEL% EQU 0 goto backend_ready
    timeout /t 2 /nobreak >nul
    goto wait_loop

:backend_ready
echo      Backend bereit.

REM ── 4. Python-Abhaengigkeiten fuer Vision-Pipeline ─────────
echo [4/5] Pruefe Python-Umgebung fuer Vision-Pipeline ...
python --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo FEHLER: Python nicht gefunden. Bitte Python 3.11+ installieren.
    pause
    exit /b 1
)

if not exist vision\venv (
    echo      Erstelle virtuelle Umgebung vision\venv ...
    python -m venv vision\venv
)

echo      Installiere Abhaengigkeiten (kann beim ersten Start dauern) ...
vision\venv\Scripts\pip install -r vision\requirements.txt --quiet

REM ── 5. Vision-Pipeline mit Webcam starten ──────────────────
echo [5/5] Starte Vision-Pipeline mit Webcam (Geraet 0) ...
echo.
echo  -----------------------------------------------
echo   Frontend:  http://localhost:3000
echo   API Docs:  http://localhost:8000/api/v1/docs
echo   Voice:     http://localhost:8001
echo  -----------------------------------------------
echo.
echo  Jarvis hoert zu. Strg+C zum Beenden.
echo.

set BACKEND_URL=http://localhost:8000/api/v1
set CAMERA_ID=00000000-0000-0000-0000-000000000001
set WEBCAM_MODE=true
set WEBCAM_DEVICE_ID=0
set MOCK_MODE=false
set DETECTION_CONFIDENCE=0.45

cd vision
..\vision\venv\Scripts\python pipeline\main.py
cd ..

pause
