"""Application settings, loaded from environment variables / .env file."""
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET_KEY = "dev-only-change-me"


class Settings(BaseSettings):
    # "development" (default) or "production". Production refuses to start with unsafe settings.
    environment: str = "development"
    # SQLite for development. Hosting providers give a PostgreSQL URL: just paste it here.
    database_url: str = "sqlite:///./placemate.db"
    # CHANGE THIS in .env for any real deployment
    secret_key: str = DEFAULT_SECRET_KEY
    # Websites allowed to call this API from a browser, comma separated
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # --- AI provider: "none" (rule-based), "gemini" or "anthropic" ---
    llm_provider: str = "none"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-5-5"
    llm_timeout_seconds: float = 30.0  # per request; worst case = timeout x attempts
    llm_max_attempts: int = 2  # retries on 429/5xx only
    # Gemini 3.x models 'think' before answering, which is slow. 'low' = fast. Use '' for older models.
    gemini_thinking_level: str = "low"

    # --- Embeddings for RAG: "none" (keyword/BM25 search) or "gemini" (vector search) ---
    embedding_provider: str = "none"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768  # 0 = model default (3072, much larger to store)

    # --- RAG / chat limits ---
    chunk_size: int = 800  # characters per chunk
    chunk_overlap: int = 150
    # If a student's notes total at most this many characters, the coach gives ALL of them to the AI
    # (no search step to get wrong, works in any language). Larger notes use search.
    context_stuffing_chars: int = 15000
    retrieval_top_k: int = 6
    max_documents_per_user: int = 20
    max_chunks_per_document: int = 300
    max_chat_messages_per_day: int = 100

    # --- Resume upload limits ---
    max_upload_mb: float = 5.0
    max_analyses_per_day: int = 20  # protects your API quota from abuse

    # --- Automation (n8n) ---
    # Shared secret n8n sends in the X-API-Key header. Empty = automation endpoints are disabled.
    n8n_api_key: str = ""
    frontend_url: str = "http://localhost:5173"  # link placed inside reminder emails

    # --- Login brute-force protection ---
    login_max_failures: int = 5
    login_window_seconds: int = 900  # 15 minutes

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Hosts hand out 'postgres://...' or 'postgresql://...'; SQLAlchemy needs the driver named."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @model_validator(mode="after")
    def refuse_unsafe_production(self):
        if self.environment.lower() == "production":
            if self.secret_key == DEFAULT_SECRET_KEY or len(self.secret_key) < 32:
                raise ValueError("In production, SECRET_KEY must be a random string of at least 32 characters")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
