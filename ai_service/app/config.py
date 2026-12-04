from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    service_name: str = "Anveshak AI Document Intelligence Service"
    service_version: str = "0.2.0-phase-b"
    host: str = "127.0.0.1"
    port: int = 8001
    log_level: str = "info"
    max_file_size_bytes: int = 20 * 1024 * 1024  # 20 MB
    max_pages: int = 150
    ocr_min_chars_per_page: int = 30
    internal_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    rag_abstention_threshold: float = 0.34
    allowed_origins: str = "http://localhost:5001,http://localhost:5173,http://localhost:5174"

    model_config = SettingsConfigDict(
        env_prefix="AI_SERVICE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
