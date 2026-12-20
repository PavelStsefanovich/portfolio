"""Pydantic schema for the editable PROFILE keys matching frontend/src/data/siteContent.ts."""

from __future__ import annotations

from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


def _validate_http_url(value: str) -> str:
    cleaned = value.strip()
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must be a valid http:// or https:// URL.")
    return cleaned


class ProfileConfig(BaseModel):
    """Portable profile metadata driving Header, Hero, Craft footnote, Projects link & Footer."""

    name: str = Field(min_length=1, max_length=100)
    domain: str = Field(min_length=1, max_length=120)
    city: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=160)
    roleLine: str = Field(min_length=1, max_length=160)  # noqa: N815
    bio: str = Field(min_length=1, max_length=600)
    experienceTagline: str = Field(min_length=1, max_length=120)  # noqa: N815
    githubUrl: str = Field(min_length=8, max_length=2048)  # noqa: N815
    linkedinUrl: str = Field(min_length=8, max_length=2048)  # noqa: N815

    @field_validator(
        "name",
        "domain",
        "city",
        "location",
        "roleLine",
        "bio",
        "experienceTagline",
        "githubUrl",
        "linkedinUrl",
        mode="before",
    )
    @classmethod
    def _strip_str(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("githubUrl", "linkedinUrl")
    @classmethod
    def _check_url(cls, value: str) -> str:
        return _validate_http_url(value)
