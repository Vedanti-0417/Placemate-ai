"""Application settings, loaded from environment variables / .env file."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # SQLite for development; switch to PostgreSQL by changing this URL
    database_url: str = "sqlite:///./placemate.db"
    # CHANGE THIS in .env for any real deployment
    secret_key: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # --- AI provider: "none" (rule-based), "gemini" or "anthropic" ---
    llm_provider: str = "none"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    llm_timeout_seconds: float = 60.0

    # --- Resume upload limits ---
    max_upload_mb: float = 5.0
    max_analyses_per_day: int = 20  # protects your API quota from abuse

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
