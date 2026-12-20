"""Aggregated portable portfolio configuration bundle and import schema."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from portfolio_api.data.craft_models import CraftItem
from portfolio_api.data.notes_models import FieldNoteImportItem
from portfolio_api.data.profile_models import ProfileConfig
from portfolio_api.data.repos_models import FeaturedRepo, FeaturedRepoImportItem


class SiteConfigBundle(BaseModel):
    """Non-note site configuration persisted together in private feed/site-config.json."""

    profile: ProfileConfig | None = None
    craft: list[CraftItem] | None = None
    repos: list[FeaturedRepo] | None = None


class PortfolioConfigImportRequest(BaseModel):
    """Unified import payload updating any combination of profile, craft, repos, and notes."""

    mode: Literal["merge", "replace"] = "merge"
    profile: ProfileConfig | None = None
    craft: list[CraftItem] | None = Field(default=None, min_length=4, max_length=4)
    repos: list[FeaturedRepoImportItem] | None = Field(default=None, max_length=100)
    notes: list[FieldNoteImportItem] | None = Field(default=None, max_length=200)
