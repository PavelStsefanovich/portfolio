"""Typed settings loader merging backend/config/*.yaml and PORTFOLIO_* env vars."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict


def _find_config_dir() -> Path:
    """Locate the backend config/ directory in the workspace or Lambda bundle root."""
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "config"
        if candidate.is_dir() and (candidate / "app.default.yaml").is_file():
            return candidate
    return Path.cwd() / "config"


def _find_workspace_root() -> Path:
    """Resolve repository root from backend/config/ or current working directory."""
    config_dir = _find_config_dir()
    if config_dir.parent.name == "backend":
        return config_dir.parent.parent
    return Path.cwd()


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge two dictionaries without mutating inputs."""
    merged: dict[str, Any] = dict(base)
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _load_yaml_config(environment: str, config_dir: Path | None = None) -> dict[str, Any]:
    resolved_dir = config_dir or _find_config_dir()
    default_path = resolved_dir / "app.default.yaml"
    env_path = resolved_dir / f"{environment}.yaml"

    data: dict[str, Any] = {}
    if default_path.is_file():
        loaded = yaml.safe_load(default_path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded, dict):
            data = loaded
    if env_path.is_file():
        loaded_env = yaml.safe_load(env_path.read_text(encoding="utf-8")) or {}
        if isinstance(loaded_env, dict):
            data = _deep_merge(data, loaded_env)
    return data


class AwsConfig(BaseModel):
    """AWS runtime bindings."""

    region: str = "us-east-1"
    content_bucket_name: str = ""
    cloudfront_distribution_id: str = ""
    cloudfront_distribution_id_ssm_param: str = ""
    cognito_user_pool_id: str = ""
    cognito_client_id: str = ""


class AuthConfig(BaseModel):
    """Single-owner OIDC authentication and dev bypass guardrails."""

    allow_dev_auth_bypass: bool = False
    owner_email: str = ""
    oidc_issuer: str = ""
    oidc_audience: str = ""
    oidc_jwks_url: str = ""


class ContactConfig(BaseModel):
    """Contact email delivery and anti-spam constraints."""

    sender_email: str = "noreply@stsefanovich.com"
    recipient_email: str = ""
    max_urls: int = 2


class NotesConfig(BaseModel):
    """Field Notes storage and URL preview settings."""

    storage_backend: Literal["local", "s3"] = "local"
    page_size: int = 6
    fetch_timeout_seconds: int = 6


class PowConfig(BaseModel):
    """Stateless SHA-256 Proof-of-Work verification settings."""

    difficulty: int = 4
    min_fill_seconds: int = 2
    challenge_ttl_seconds: int = 300
    hmac_secret: str = ""


class AppSettings(BaseSettings):
    """Root settings populated from backend/config/*.yaml and PORTFOLIO_* env vars."""

    model_config = SettingsConfigDict(
        env_prefix="PORTFOLIO_",
        env_nested_delimiter="__",
        extra="ignore",
    )

    environment: str = "dev"
    mailer_backend: Literal["local", "ses"] = "local"
    local_data_dir: str = ".local-data"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "https://pavel.stsefanovich.com"]
    )

    aws: AwsConfig = Field(default_factory=AwsConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    contact: ContactConfig = Field(default_factory=ContactConfig)
    notes: NotesConfig = Field(default_factory=NotesConfig)
    pow: PowConfig = Field(default_factory=PowConfig)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Prioritize explicit init args -> env vars -> YAML defaults."""
        return (
            init_settings,
            env_settings,
            dotenv_settings,
            file_secret_settings,
        )

    @classmethod
    def load(
        cls,
        environment: str | None = None,
        config_dir: Path | None = None,
    ) -> "AppSettings":
        """Load YAML defaults for target env and let PORTFOLIO_* env vars override."""
        env_name = environment or os.getenv("PORTFOLIO_ENV", "dev")
        yaml_data = _load_yaml_config(env_name, config_dir=config_dir)
        yaml_data.setdefault("environment", env_name)

        class _EnvOverYamlSettings(cls):  # type: ignore[misc, valid-type]
            @classmethod
            def settings_customise_sources(
                cls_inner,
                settings_cls: type[BaseSettings],
                init_settings: PydanticBaseSettingsSource,
                env_settings: PydanticBaseSettingsSource,
                dotenv_settings: PydanticBaseSettingsSource,
                file_secret_settings: PydanticBaseSettingsSource,
            ) -> tuple[PydanticBaseSettingsSource, ...]:
                return (
                    env_settings,
                    dotenv_settings,
                    init_settings,
                    file_secret_settings,
                )

        loaded = _EnvOverYamlSettings(**yaml_data)
        return cls.model_validate(loaded.model_dump())

    def resolved_oidc_issuer(self) -> str:
        """Return explicit OIDC issuer URL or derive it from Cognito pool config."""
        if issuer := self.auth.oidc_issuer.strip():
            return issuer
        if pool_id := self.aws.cognito_user_pool_id.strip():
            return f"https://cognito-idp.{self.aws.region}.amazonaws.com/{pool_id}"
        return ""

    def resolved_oidc_audience(self) -> str:
        """Return explicit OIDC audience/client ID or fall back to Cognito client ID."""
        return self.auth.oidc_audience.strip() or self.aws.cognito_client_id.strip()

    def resolved_oidc_jwks_url(self) -> str:
        """Return explicit JWKS URL or derive standard OIDC well-known JWKS endpoint."""
        if jwks_url := self.auth.oidc_jwks_url.strip():
            return jwks_url
        if issuer := self.resolved_oidc_issuer():
            return f"{issuer.rstrip('/')}/.well-known/jwks.json"
        return ""

    def resolved_local_data_root(self) -> Path:
        """Resolve local data root directory against workspace root when relative."""
        base = Path(self.local_data_dir)
        return base if base.is_absolute() else _find_workspace_root() / base

    def resolved_local_data_path(self) -> Path:
        """Resolve local contact message JSONL path."""
        return self.resolved_local_data_root() / "contact-messages.jsonl"

    def resolved_local_content_dir(self) -> Path:
        """Resolve local Field Notes content directory (.local-data/content/)."""
        return self.resolved_local_data_root() / "content"


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached application settings instance."""
    return AppSettings.load()
