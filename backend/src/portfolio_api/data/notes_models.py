"""Pydantic schemas for Field Notes feed items, previews, and manifests."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from portfolio_api.data.craft_models import CraftItem
from portfolio_api.data.profile_models import ProfileConfig
from portfolio_api.data.repos_models import FeaturedRepo

FieldNoteKind = Literal["video", "article"]


class FieldNote(BaseModel):
    """Published Field Note stored in S3/local content storage."""

    id: str
    url: str
    title: str
    summary: str = ""
    note: str = ""
    domain: str
    tags: list[str] = Field(default_factory=list)
    kind: FieldNoteKind = "article"
    thumbnail_path: str | None = None
    pinned: bool = False
    created_at: str
    updated_at: str


class FieldNotesManifest(BaseModel):
    """Static manifest consumed by the frontend for pages, tags, profile, repos, and craft."""

    total: int
    page_size: int
    total_pages: int
    tags: list[str] = Field(default_factory=list)
    profile: ProfileConfig | None = None
    repos: list[FeaturedRepo] | None = None
    craft: list[CraftItem] | None = None
    updated_at: str


class FieldNotesPage(BaseModel):
    """Static page chunk served from /feed/page-N.json."""

    page: int
    total_pages: int
    total: int
    has_more: bool
    items: list[FieldNote]


class LinkPreviewRequest(BaseModel):
    """Input URL for fetching metadata preview."""

    url: str = Field(min_length=8, max_length=2048)


class LinkPreviewResponse(BaseModel):
    """Preview metadata returned to the owner composer modal."""

    url: str
    title: str
    summary: str
    domain: str
    kind: FieldNoteKind
    thumbnail_preview_url: str | None = None


class FieldNoteCreateRequest(BaseModel):
    """Owner request to publish a new Field Note."""

    url: str = Field(min_length=8, max_length=2048)
    title: str = Field(default="", max_length=240)
    summary: str = Field(default="", max_length=500)
    note: str = Field(default="", max_length=600)
    tags: list[str] = Field(default_factory=list, max_length=6)
    pinned: bool = False

    @field_validator("url", "title", "summary", "note", mode="before")
    @classmethod
    def _strip_str(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags", mode="before")
    @classmethod
    def _normalize_tags(cls, value: object) -> list[str]:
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


class FieldNoteUpdateRequest(BaseModel):
    """Owner request to edit an existing Field Note."""

    title: str | None = Field(default=None, min_length=1, max_length=240)
    summary: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=600)
    tags: list[str] | None = Field(default=None, max_length=6)
    pinned: bool | None = None

    @field_validator("title", "summary", "note", mode="before")
    @classmethod
    def _strip_optional(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("tags", mode="before")
    @classmethod
    def _normalize_optional_tags(cls, value: object) -> list[str] | None:
        if value is None:
            return None
        return FieldNoteCreateRequest._normalize_tags(value)


class FieldNoteImportItem(FieldNoteCreateRequest):
    """Portable Field Note record accepted by the batch import endpoint."""

    domain: str | None = None
    kind: FieldNoteKind | None = None
    created_at: str | None = None
    updated_at: str | None = None


class FieldNotesImportRequest(BaseModel):
    """Batch import payload for Field Notes."""

    mode: Literal["merge", "replace"] = "merge"
    items: list[FieldNoteImportItem] = Field(max_length=200)
