from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | test | production
    database_url: str = "sqlite:///./dawai.db"
    cors_origins: str = "http://localhost:5173"
    api_prefix: str = "/api/v1"
    rate_limit_per_minute: int = 120

    # Triage knowledge base (reviewed medical content). See docs/SAFETY.md.
    triage_dir: str = str(REPO_ROOT / "data" / "triage")
    otc_whitelist_path: str = str(REPO_ROOT / "data" / "safety" / "otc_ingredients.csv")
    allow_unreviewed_rules: bool = False  # NEVER true in production

    # Verify the real number with the team before launch.
    emergency_number: str = "123"

    llm_provider: str = "none"  # none | <provider id> (see app/rag/llm.py)

    # RAG over reviewed knowledge cards (docs/RAG.md)
    rag_enabled: bool = True
    knowledge_cards_dir: str = str(REPO_ROOT / "data" / "knowledge_cards")
    rag_db_path: str = "./rag.db"
    rag_embedder: str = "hash"  # "hash" = dev/test only; production: "BAAI/bge-m3"
    rag_min_dense: float = 0.35

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
