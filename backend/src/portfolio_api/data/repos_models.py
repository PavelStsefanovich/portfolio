"""Pydantic schemas for Featured Repositories CRUD, reordering, and import/export."""

from __future__ import annotations

from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator

RepoIcon = Literal["layers", "shield", "terminal", "zap", "code", "database"]


def _validate_http_url(value: str) -> str:
    cleaned = value.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Repository URL must be a valid http:// or https:// URL.")
    return cleaned


def _normalize_highlights(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in value:
        if not isinstance(raw, str):
            continue
        tag = raw.strip()
        if tag and tag.lower() not in seen:
            seen.add(tag.lower())
            cleaned.append(tag[:32])
    return cleaned[:6]


class FeaturedRepo(BaseModel):
    """Published Featured Repository card stored in S3/local content storage."""

    id: str
    name: str
    language: str
    description: str
    url: str
    icon: RepoIcon = "layers"
    highlights: list[str] = Field(default_factory=list)
    pinned: bool = False
    created_at: str
    updated_at: str


class FeaturedRepoCreateRequest(BaseModel):
    """Owner request to publish a new Featured Repository."""

    name: str = Field(min_length=1, max_length=100)
    language: str = Field(min_length=1, max_length=60)
    description: str = Field(min_length=1, max_length=500)
    url: str = Field(min_length=8, max_length=2048)
    icon: RepoIcon = "layers"
    highlights: list[str] = Field(default_factory=list, max_length=6)
    pinned: bool = False

    @field_validator("name", "language", "description", "url", mode="before")
    @classmethod
    def _strip_str(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _validate_http_url(value)

    @field_validator("highlights", mode="before")
    @classmethod
    def _clean_highlights(cls, value: object) -> list[str]:
        return _normalize_highlights(value)


class FeaturedRepoUpdateRequest(BaseModel):
    """Owner request to edit an existing Featured Repository."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    language: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, min_length=1, max_length=500)
    url: str | None = Field(default=None, min_length=8, max_length=2048)
    icon: RepoIcon | None = None
    highlights: list[str] | None = Field(default=None, max_length=6)
    pinned: bool | None = None

    @field_validator("name", "language", "description", "url", mode="before")
    @classmethod
    def _strip_optional(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("url")
    @classmethod
    def _check_optional_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_http_url(value)

    @field_validator("highlights", mode="before")
    @classmethod
    def _clean_optional_highlights(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return _normalize_highlights(value)


class FeaturedRepoImportItem(FeaturedRepoCreateRequest):
    """Portable Featured Repository record accepted by the import endpoint."""

    id: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class FeaturedReposImportRequest(BaseModel):
    """Batch import payload for Featured Repositories."""

    mode: Literal["merge", "replace"] = "merge"
    items: list[FeaturedRepoImportItem] = Field(max_length=100)


class CardReorderRequest(BaseModel):
    """Shared reorder request payload for Field Notes and Featured Repositories."""

    ordered_ids: list[str] = Field(min_length=1, max_length=500)
