"""Application settings with DAWAI_ env prefix and production fail-fast validation."""

import tempfile
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ALLOWED_IMAGE_HOST = "pub-843223ddc562452ba36cfb7886363622.r2.dev"
API_PREFIX = "/api/v1"


def _default_database_url() -> str:
    db_path = (REPO_ROOT / "data" / "dawai.db").resolve()
    return f"sqlite:///{db_path.as_posix()}"


def _default_rag_db_path(data: dict[str, object]) -> str:
    if data.get("env") == "production":
        return str(Path(tempfile.gettempdir()) / "rag.db")
    return str(BACKEND_DIR / "rag.db")


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _validate_https_origin(origin: str) -> None:
    if "*" in origin:
        raise RuntimeError("Wildcard CORS origins are forbidden in production.")
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or "@" in parsed.netloc
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError("Every DAWAI_CORS_ORIGINS entry in production must be an https:// origin.")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="DAWAI_",
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Literal["development", "test", "production"] = "development"
    database_url: str = Field(default_factory=_default_database_url)
    cors_origins: str = "http://localhost:5173"
    api_prefix: Literal["/api/v1"] = API_PREFIX
    rate_limit_per_minute: int = Field(default=120, ge=1, le=1000)
    rate_limit_expensive_per_minute: int = Field(default=10, ge=1, le=100)
    trusted_proxy_ips: str = ""
    expose_image_urls: bool = True
    allowed_image_hosts: str = DEFAULT_ALLOWED_IMAGE_HOST
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    vision_api_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("DAWAI_VISION_API_URL", "VISION_API_URL", "vision_api_url"),
    )
    vision_api_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices(
            "DAWAI_VISION_API_TOKEN", "VISION_API_TOKEN", "vision_api_token"
        ),
    )
    vision_timeout_seconds: float = Field(
        default=45.0,
        gt=0,
        le=300.0,
        validation_alias=AliasChoices(
            "DAWAI_VISION_TIMEOUT_SECONDS", "VISION_TIMEOUT_SECONDS", "vision_timeout_seconds"
        ),
    )
    nominatim_search_url: str = "https://nominatim.openstreetmap.org/search"
    osm_user_agent: str = "Dawaii/0.3 (nearby-pharmacies)"

    # Chat uses reviewed triage content; empty content keeps symptom guidance unavailable.
    triage_dir: str = str(REPO_ROOT / "data" / "triage")
    otc_whitelist_path: str = str(REPO_ROOT / "data" / "safety" / "otc_ingredients.csv")
    allow_unreviewed_rules: bool = False
    emergency_number: str = "123"

    # Hash embeddings are deterministic and offline, for development and tests.
    rag_enabled: bool = True
    rag_db_path: str = Field(default_factory=_default_rag_db_path)
    rag_embedder: str = "hash"
    rag_top_k: int = Field(default=4, ge=1, le=25)
    rag_min_dense: float = Field(default=0.35, ge=-1.0, le=1.0)

    # Optional presentation only. Incomplete/invalid provider settings fall back locally.
    llm_enabled: bool = False
    llm_base_url: str | None = None
    llm_api_key: SecretStr | None = Field(default=None, repr=False)
    llm_model: str | None = None
    llm_timeout_seconds: float = Field(default=2.0, ge=0.1, le=10.0)
    llm_max_response_bytes: int = Field(default=16384, ge=1024, le=65536)

    @field_validator("nominatim_search_url")
    @classmethod
    def _validate_nominatim_search_url(cls, value: str) -> str:
        cleaned = value.strip()
        parsed = urlsplit(cleaned)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or any(character.isspace() for character in cleaned)
        ):
            raise ValueError("DAWAI_NOMINATIM_SEARCH_URL must be an HTTPS URL without credentials or a query.")
        return cleaned

    @field_validator("osm_user_agent")
    @classmethod
    def _validate_osm_user_agent(cls, value: str) -> str:
        cleaned = value.strip()
        if not 8 <= len(cleaned) <= 200 or any(not 32 <= ord(character) <= 126 for character in cleaned):
            raise ValueError("DAWAI_OSM_USER_AGENT must identify the application without control characters.")
        return cleaned

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        url = value.strip()
        if not url:
            raise ValueError("DAWAI_DATABASE_URL must not be empty.")
        if url in ("sqlite://", "sqlite:///:memory:"):
            return url
        if url.startswith("sqlite:///") and not url.startswith("sqlite:///file:"):
            raw_path = url[len("sqlite:///") :]
            p = Path(raw_path)
            if not p.is_absolute():
                p = (REPO_ROOT / p).resolve()
                return f"sqlite:///{p.as_posix()}"
        return url

    @field_validator("cors_origins")
    @classmethod
    def _reject_wildcard_cors(cls, value: str) -> str:
        for origin in _split_csv(value):
            if "*" in origin:
                raise ValueError("Wildcard '*' is forbidden in DAWAI_CORS_ORIGINS.")
        return value

    @field_validator("trusted_proxy_ips")
    @classmethod
    def _validate_trusted_proxy_ips(cls, value: str) -> str:
        for raw_ip in _split_csv(value):
            try:
                ip_address(raw_ip)
            except ValueError as exc:
                raise ValueError("DAWAI_TRUSTED_PROXY_IPS must contain valid IP addresses.") from exc
        return value

    @field_validator("allowed_image_hosts")
    @classmethod
    def _validate_allowed_image_hosts(cls, value: str) -> str:
        cleaned: list[str] = []
        for raw_host in _split_csv(value):
            host = raw_host.lower()
            if "*" in host:
                raise ValueError("Wildcard '*' is forbidden in DAWAI_ALLOWED_IMAGE_HOSTS.")
            if any(ch in host for ch in ("/", ":", "@", "?", "#", " ", "\t", "\r", "\n")):
                raise ValueError("DAWAI_ALLOWED_IMAGE_HOSTS entries must be bare hostnames.")
            cleaned.append(host)
        return ",".join(cleaned)

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("vision_api_url", mode="before")
    @classmethod
    def _validate_vision_api_url(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            return None
        parsed = urlsplit(cleaned)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc or "@" in parsed.netloc:
            raise ValueError("VISION_API_URL must be a valid http:// or https:// URL.")
        return cleaned.rstrip("/")

    @field_validator("vision_api_token", mode="before")
    @classmethod
    def _normalize_vision_api_token(cls, value: object) -> object:
        if value is None:
            return None
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        return cleaned or None

    @property
    def VISION_API_URL(self) -> str | None:
        return self.vision_api_url

    @property
    def VISION_API_TOKEN(self) -> str | None:
        return self.vision_api_token

    @property
    def VISION_TIMEOUT_SECONDS(self) -> float:
        return self.vision_timeout_seconds

    @property
    def cors_list(self) -> list[str]:
        return _split_csv(self.cors_origins)

    @property
    def trusted_proxy_list(self) -> list[str]:
        return _split_csv(self.trusted_proxy_ips)

    @property
    def trusted_proxy_set(self) -> frozenset[str]:
        return frozenset(self.trusted_proxy_list)

    @property
    def allowed_image_host_list(self) -> list[str]:
        return [h.lower() for h in _split_csv(self.allowed_image_hosts)]

    @property
    def allowed_image_host_set(self) -> frozenset[str]:
        return frozenset(self.allowed_image_host_list)

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    def validate_for_production(
        self,
        *,
        docs_enabled: bool = False,
        db_reachable: bool | None = None,
        schema_version: int | None = None,
        expected_schema_version: int | None = None,
    ) -> None:
        """Fail fast on insecure or mismatched configuration when DAWAI_ENV=production."""
        if not self.is_production:
            return
        if docs_enabled:
            raise RuntimeError("API documentation endpoints must be disabled in production.")
        origins = self.cors_list
        if not origins:
            raise RuntimeError("DAWAI_CORS_ORIGINS must list at least one https:// origin in production.")
        for origin in origins:
            _validate_https_origin(origin)
        for host in self.allowed_image_host_list:
            if "*" in host:
                raise RuntimeError("Wildcard '*' is forbidden in DAWAI_ALLOWED_IMAGE_HOSTS.")
        if db_reachable is False:
            raise RuntimeError("Database is not reachable in read-only mode.")
        if expected_schema_version is not None and schema_version != expected_schema_version:
            raise RuntimeError("Database schema_version does not match application SCHEMA_VERSION.")

    def __repr__(self) -> str:
        # Never expose credentials, database URLs, or redacted settings values.
        return f"Settings(env={self.env!r}, log_level={self.log_level!r})"

    def __str__(self) -> str:
        return self.__repr__()


@lru_cache
def get_settings() -> Settings:
    return Settings()
