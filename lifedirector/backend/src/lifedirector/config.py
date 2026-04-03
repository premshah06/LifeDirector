from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # App
    app_env: str = "development"
    secret_key: str = "change-me-in-production"
    allowed_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # Database
    database_url: str = "sqlite:////data/lifedirector.db"

    # Ollama
    ollama_host: str = "http://ollama:11434"
    ollama_narrative_model: str = "llama3.2"
    ollama_prompt_model: str = "llama3.2"
    ollama_timeout_seconds: int = 120

    # Whisper
    whisper_asr_url: str = "http://whisper:9000"
    whisper_model: str = "base"
    whisper_language: str = "en"

    # fal.ai image generation
    fal_key: str = ""
    fal_model: str = "fal-ai/fast-sdxl"
    fal_image_size: str = "landscape_16_9"
    fal_inference_steps: int = 30
    max_images_per_user: int = 50

    # File storage
    data_dir: str = "/data"
    images_dir: str = "/data/images"
    audio_dir: str = "/data/audio"
    max_audio_size_mb: int = 25

    # Rate limiting
    rate_limit_entries_per_minute: int = 10

    # Narrative generation
    narrative_sliding_window: int = 10
    narrative_max_tokens: int = 4000
    narrative_debounce_seconds: int = 300

    # Sentry
    sentry_dsn: str = ""

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def max_audio_size_bytes(self) -> int:
        return self.max_audio_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
