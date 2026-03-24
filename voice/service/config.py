from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    BACKEND_URL: str = "http://backend:8000/api/v1"
    WHISPER_MODEL: str = "base"  # tiny/base/small/medium
    TTS_MODEL: str = "tts_models/de/thorsten/tacotron2-DDC"
    LANGUAGE: str = "de"
    MOCK_ASR: bool = False  # set True for testing without GPU
    HOST: str = "0.0.0.0"
    PORT: int = 8001

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
