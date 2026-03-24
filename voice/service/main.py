from __future__ import annotations

import base64
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, UploadFile, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from loguru import logger

from .config import settings
from .asr import ASRService
from .tts import TTSService
from .dialog import DialogManager, DialogResponse


# ---------------------------------------------------------------------------
# Application state
# ---------------------------------------------------------------------------

asr_service: Optional[ASRService] = None
tts_service: Optional[TTSService] = None
dialog_manager: Optional[DialogManager] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global asr_service, tts_service, dialog_manager
    logger.info("Starting Voice Service…")
    asr_service = ASRService(
        model_name=settings.WHISPER_MODEL,
        language=settings.LANGUAGE,
        mock=settings.MOCK_ASR,
    )
    tts_service = TTSService(model_name=settings.TTS_MODEL, mock=settings.MOCK_ASR)
    dialog_manager = DialogManager(backend_url=settings.BACKEND_URL)
    logger.info("Voice Service ready.")
    yield
    logger.info("Shutting down Voice Service…")
    if dialog_manager:
        await dialog_manager.close()


app = FastAPI(title="Where_is Voice Service", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class TextCommandRequest(BaseModel):
    text: str


class TranscriptionResponse(BaseModel):
    text: str


class VoiceCommandResponse(BaseModel):
    response_text: str
    intent: str
    data: dict = {}
    success: bool = True
    audio_base64: Optional[str] = None


class StatusResponse(BaseModel):
    status: str
    asr_model: str
    tts_model: str
    mock_mode: bool
    language: str


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/voice/status", response_model=StatusResponse)
async def get_status():
    """Health check endpoint."""
    return StatusResponse(
        status="ok",
        asr_model=settings.WHISPER_MODEL,
        tts_model=settings.TTS_MODEL,
        mock_mode=settings.MOCK_ASR,
        language=settings.LANGUAGE,
    )


@app.post("/voice/transcribe", response_model=TranscriptionResponse)
async def transcribe_audio(file: UploadFile = File(...)):
    """Upload an audio file and receive its transcription."""
    if asr_service is None:
        raise HTTPException(status_code=503, detail="ASR service not initialised")

    audio_bytes = await file.read()
    filename = file.filename or "audio.wav"
    fmt = filename.rsplit(".", 1)[-1] if "." in filename else "wav"

    try:
        text = asr_service.transcribe_audio(audio_bytes, format=fmt)
    except Exception as exc:
        logger.error(f"Transcription error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

    return TranscriptionResponse(text=text)


@app.post("/voice/command/text", response_model=VoiceCommandResponse)
async def command_from_text(body: TextCommandRequest):
    """Accept a text command, process it through dialog, and return TTS audio."""
    if dialog_manager is None or tts_service is None:
        raise HTTPException(status_code=503, detail="Services not initialised")

    dialog_resp: DialogResponse = await dialog_manager.handle_command(body.text)

    # Synthesise response
    try:
        audio_bytes = tts_service.synthesize(dialog_resp.response_text)
        audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
    except Exception as exc:
        logger.warning(f"TTS error (non-fatal): {exc}")
        audio_b64 = None

    return VoiceCommandResponse(
        response_text=dialog_resp.response_text,
        intent=dialog_resp.intent,
        data=dialog_resp.data,
        success=dialog_resp.success,
        audio_base64=audio_b64,
    )


@app.post("/voice/command/audio", response_model=VoiceCommandResponse)
async def command_from_audio(file: UploadFile = File(...)):
    """Upload audio → transcribe → dialog → TTS response."""
    if asr_service is None or dialog_manager is None or tts_service is None:
        raise HTTPException(status_code=503, detail="Services not initialised")

    audio_bytes = await file.read()
    filename = file.filename or "audio.wav"
    fmt = filename.rsplit(".", 1)[-1] if "." in filename else "wav"

    try:
        text = asr_service.transcribe_audio(audio_bytes, format=fmt)
    except Exception as exc:
        logger.error(f"ASR error: {exc}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {exc}")

    logger.info(f"Transcribed: {text!r}")

    dialog_resp: DialogResponse = await dialog_manager.handle_command(text)

    try:
        audio_out = tts_service.synthesize(dialog_resp.response_text)
        audio_b64 = base64.b64encode(audio_out).decode("utf-8")
    except Exception as exc:
        logger.warning(f"TTS error (non-fatal): {exc}")
        audio_b64 = None

    return VoiceCommandResponse(
        response_text=dialog_resp.response_text,
        intent=dialog_resp.intent,
        data=dialog_resp.data,
        success=dialog_resp.success,
        audio_base64=audio_b64,
    )


# ---------------------------------------------------------------------------
# WebSocket: real-time voice streaming
# ---------------------------------------------------------------------------

@app.websocket("/voice/ws")
async def voice_websocket(websocket: WebSocket):
    """Real-time voice streaming.

    Protocol:
      Client → server: binary audio chunks (PCM/WAV) or JSON text commands
      Server → client: JSON with {type, payload}
    """
    await websocket.accept()
    logger.info(f"WebSocket connected: {websocket.client}")

    audio_buffer: bytearray = bytearray()

    try:
        while True:
            data = await websocket.receive()

            if "bytes" in data and data["bytes"]:
                # Accumulate audio chunks
                audio_buffer.extend(data["bytes"])

                # Simple end-of-utterance heuristic: process on silence marker
                # (in production you'd use VAD; here we process every 2 s worth of data)
                # 16kHz mono 16-bit ≈ 32000 bytes/s  → ~64000 bytes for 2 s
                if len(audio_buffer) >= 64_000:
                    await _process_ws_audio(websocket, bytes(audio_buffer))
                    audio_buffer.clear()

            elif "text" in data and data["text"]:
                import json
                try:
                    msg = json.loads(data["text"])
                except json.JSONDecodeError:
                    msg = {"type": "text", "payload": data["text"]}

                msg_type = msg.get("type", "text")

                if msg_type == "flush" and audio_buffer:
                    await _process_ws_audio(websocket, bytes(audio_buffer))
                    audio_buffer.clear()

                elif msg_type == "text":
                    text = msg.get("payload", "")
                    if text and dialog_manager:
                        resp = await dialog_manager.handle_command(text)
                        await websocket.send_json({
                            "type": "dialog",
                            "payload": {
                                "response_text": resp.response_text,
                                "intent": resp.intent,
                                "success": resp.success,
                            },
                        })

                elif msg_type == "ping":
                    await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as exc:
        logger.error(f"WebSocket error: {exc}")
        await websocket.close(code=1011)


async def _process_ws_audio(websocket: WebSocket, audio_bytes: bytes):
    if asr_service is None or dialog_manager is None:
        return
    try:
        text = asr_service.transcribe_audio(audio_bytes, format="wav")
        if not text:
            return
        await websocket.send_json({"type": "transcript", "payload": text})

        resp = await dialog_manager.handle_command(text)
        payload = {
            "response_text": resp.response_text,
            "intent": resp.intent,
            "success": resp.success,
        }
        if tts_service:
            try:
                audio_out = tts_service.synthesize(resp.response_text)
                import base64
                payload["audio_base64"] = base64.b64encode(audio_out).decode("utf-8")
            except Exception:
                pass
        await websocket.send_json({"type": "dialog", "payload": payload})
    except Exception as exc:
        logger.error(f"WS audio processing error: {exc}")
        await websocket.send_json({"type": "error", "payload": str(exc)})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "service.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
    )
