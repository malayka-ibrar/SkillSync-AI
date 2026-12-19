import json
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg2://skillsync_user:change_me@localhost:5432/skillsync"
    SECRET_KEY: str = "dev-only-change-me-please-use-a-long-random-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # AI provider: deterministic | local | ollama | gemini
    AI_PROVIDER: str = "local"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"

    # Discovery
    ENABLE_SCHEDULER: bool = True
    DISCOVERY_INTERVAL_MINUTES: int = 30
    JOB_EXPIRY_DAYS: int = 7
    JOB_MAX_AGE_DAYS: int = 60
    HTTP_TIMEOUT_SECONDS: int = 20
    CRAWLER_USER_AGENT: str = "SkillSyncAI/1.0 (university project; contact: set-your-email@example.com)"

    # Matching weights (must be JSON). Normalised to sum to 1 at runtime.
    MATCH_WEIGHTS: str = '{"skills":0.40,"experience":0.25,"category":0.15,"budget":0.10,"preferences":0.10}'
    MIN_SUITABLE_SCORE: float = 0.25
    REFINE_FETCHES_SOURCES: bool = True  # when no suitable jobs are found, the refine step may crawl sources (intervals still respected)

    RATE_LIMIT_ENABLED: bool = True

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def match_weights(self) -> dict:
        w = json.loads(self.MATCH_WEIGHTS)
        total = sum(w.values()) or 1.0
        return {k: v / total for k, v in w.items()}

    @property
    def psycopg_url(self) -> str:
        return self.DATABASE_URL.replace("postgresql+psycopg2://", "postgresql://")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
