import os
import tempfile
from typing import Optional
from loguru import logger


MOCK_PHRASES = [
    "Wo ist mein Schlüssel?",
    "Siehst du gerade meinen Teller?",
    "Wo sind meine Schlüssel?",
    "Füge dieses Objekt hinzu.",
    "Wie spät ist es?",
    "Status.",
]

_mock_phrase_index = 0


class ASRService:
    """Automatic Speech Recognition using OpenAI Whisper."""

    def __init__(self, model_name: str = "base", language: str = "de", mock: bool = False):
        self.model_name = model_name
        self.language = language
        self.mock = mock
        self._model = None  # lazy loading

    def _load_model(self):
        if self._model is None and not self.mock:
            logger.info(f"Loading Whisper model '{self.model_name}'...")
            import whisper
            self._model = whisper.load_model(self.model_name)
            logger.info("Whisper model loaded.")
        return self._model

    def transcribe_audio(self, audio_bytes: bytes, format: str = "wav") -> str:
        """Transcribe raw audio bytes.

        Args:
            audio_bytes: Raw audio data.
            format: File extension hint (wav, mp3, ogg, webm, etc.).

        Returns:
            Transcribed text string.
        """
        if self.mock:
            return self._mock_response()

        suffix = f".{format}" if not format.startswith(".") else format
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            return self.transcribe_file(tmp_path)
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    def transcribe_file(self, path: str) -> str:
        """Transcribe an audio file from disk.

        Args:
            path: Absolute path to audio file.

        Returns:
            Transcribed text string.
        """
        if self.mock:
            return self._mock_response()

        model = self._load_model()
        logger.debug(f"Transcribing file: {path}")
        result = model.transcribe(path, language=self.language, fp16=False)
        text: str = result.get("text", "").strip()
        logger.debug(f"Transcription result: {text!r}")
        return text

    def _mock_response(self) -> str:
        global _mock_phrase_index
        phrase = MOCK_PHRASES[_mock_phrase_index % len(MOCK_PHRASES)]
        _mock_phrase_index += 1
        logger.debug(f"[MOCK ASR] Returning: {phrase!r}")
        return phrase
