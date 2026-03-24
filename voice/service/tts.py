import io
import struct
import math
import tempfile
import os
from typing import Optional
from loguru import logger


def _generate_beep(frequency: float = 440.0, duration: float = 0.3, sample_rate: int = 22050) -> bytes:
    """Generate a simple sine-wave beep as WAV bytes (mock fallback)."""
    num_samples = int(sample_rate * duration)
    samples = []
    for i in range(num_samples):
        value = int(32767 * math.sin(2 * math.pi * frequency * i / sample_rate))
        samples.append(value)

    buf = io.BytesIO()
    # WAV header
    data_size = num_samples * 2
    buf.write(b"RIFF")
    buf.write(struct.pack("<I", 36 + data_size))
    buf.write(b"WAVE")
    buf.write(b"fmt ")
    buf.write(struct.pack("<I", 16))       # chunk size
    buf.write(struct.pack("<H", 1))        # PCM
    buf.write(struct.pack("<H", 1))        # mono
    buf.write(struct.pack("<I", sample_rate))
    buf.write(struct.pack("<I", sample_rate * 2))
    buf.write(struct.pack("<H", 2))        # block align
    buf.write(struct.pack("<H", 16))       # bits per sample
    buf.write(b"data")
    buf.write(struct.pack("<I", data_size))
    for s in samples:
        buf.write(struct.pack("<h", s))
    return buf.getvalue()


class TTSService:
    """Text-to-Speech using Coqui TTS with pyttsx3 fallback."""

    def __init__(self, model_name: str = "tts_models/de/thorsten/tacotron2-DDC", mock: bool = False):
        self.model_name = model_name
        self.mock = mock
        self._tts = None  # lazy

    def _load_model(self):
        if self._tts is not None:
            return self._tts
        try:
            from TTS.api import TTS as CoquiTTS
            logger.info(f"Loading Coqui TTS model '{self.model_name}'...")
            self._tts = CoquiTTS(self.model_name, progress_bar=False, gpu=False)
            logger.info("Coqui TTS model loaded.")
        except Exception as exc:
            logger.warning(f"Coqui TTS failed to load ({exc}); falling back to pyttsx3.")
            self._tts = _Pyttsx3Wrapper()
        return self._tts

    def synthesize(self, text: str) -> bytes:
        """Synthesise text and return WAV bytes.

        Args:
            text: German text to speak.

        Returns:
            WAV audio as bytes.
        """
        if self.mock:
            logger.debug(f"[MOCK TTS] Would say: {text!r}")
            return _generate_beep()

        tts = self._load_model()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            if isinstance(tts, _Pyttsx3Wrapper):
                return tts.synthesize(text, tmp_path)
            else:
                tts.tts_to_file(text=text, file_path=tmp_path)
                with open(tmp_path, "rb") as f:
                    return f.read()
        except Exception as exc:
            logger.error(f"TTS synthesis error: {exc}")
            return _generate_beep()
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


class _Pyttsx3Wrapper:
    """Thin wrapper around pyttsx3 for offline TTS fallback."""

    def __init__(self):
        import pyttsx3
        self._engine = pyttsx3.init()
        self._engine.setProperty("rate", 150)

    def synthesize(self, text: str, tmp_path: str) -> bytes:
        import pyttsx3
        self._engine.save_to_file(text, tmp_path)
        self._engine.runAndWait()
        with open(tmp_path, "rb") as f:
            return f.read()
