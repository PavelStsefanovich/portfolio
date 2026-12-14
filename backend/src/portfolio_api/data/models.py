"""Pydantic schemas for Proof-of-Work challenges and Contact submissions."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

ContactTopic = Literal["recruiting", "consulting", "open_source", "general"]

TOPIC_LABELS: dict[ContactTopic, str] = {
    "recruiting": "Role / Recruiting Inquiry",
    "consulting": "Architecture / Consulting",
    "open_source": "Open-Source / GitHub",
    "general": "General Chat",
}


class PowChallengeResponse(BaseModel):
    """Stateless HMAC-signed SHA-256 Proof-of-Work challenge."""

    salt: str
    issued_at: int
    expires_at: int
    difficulty: int
    signature: str


class PowSolution(BaseModel):
    """Client-solved SHA-256 Proof-of-Work payload submitted with the form."""

    salt: str = Field(min_length=16, max_length=128)
    issued_at: int
    expires_at: int
    difficulty: int = Field(ge=1, le=8)
    signature: str = Field(min_length=32, max_length=128)
    nonce: int = Field(ge=0)


class ContactRequest(BaseModel):
    """Validated contact form payload."""

    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    topic: ContactTopic
    company: str = Field(default="", max_length=120)
    message: str = Field(min_length=20, max_length=3000)
    website_url: str = Field(default="", max_length=256)
    pow: PowSolution

    @field_validator("name", "company", "message", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def _require_company_for_work_inquiries(self) -> "ContactRequest":
        if self.topic in ("recruiting", "consulting") and not self.company:
            raise ValueError(
                "Company or organization is required for recruiting or consulting inquiries."
            )
        return self


class ContactResponse(BaseModel):
    """Response returned on successful message delivery."""

    status: Literal["sent"] = "sent"
    message: str
