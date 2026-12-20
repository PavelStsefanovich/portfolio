"""Pydantic schemas for the editable Current Craft card (always 4 items)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

CraftTone = Literal["sky", "indigo", "emerald", "amber"]


class CraftItem(BaseModel):
    """Single row inside the Current Craft Bento tile."""

    tag: str = Field(min_length=1, max_length=12)
    tone: CraftTone
    summary: str = Field(min_length=1, max_length=160)

    @field_validator("tag", "summary", mode="before")
    @classmethod
    def _strip_str(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class CraftUpdateRequest(BaseModel):
    """Owner request replacing the 4 Current Craft rows."""

    items: list[CraftItem] = Field(min_length=4, max_length=4)
