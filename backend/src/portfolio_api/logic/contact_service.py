"""Domain service orchestrating anti-bot validation and contact email delivery."""

from __future__ import annotations

import re

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.mailer import ContactMailer
from portfolio_api.data.models import ContactRequest, ContactResponse, PowChallengeResponse
from portfolio_api.logic.pow import create_challenge, verify_solution

_URL_PATTERN = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)


class SpamDetectedError(ValueError):
    """Raised when honeypot or content heuristics flag an automated spam payload."""


class ContactService:
    """Pure contact domain service independent of FastAPI/Lambda transport."""

    def __init__(self, settings: AppSettings, mailer: ContactMailer) -> None:
        self._settings = settings
        self._mailer = mailer

    def issue_challenge(self, now: int | None = None) -> PowChallengeResponse:
        """Issue a fresh stateless Proof-of-Work challenge."""
        return create_challenge(
            secret=self._settings.pow.hmac_secret,
            difficulty=self._settings.pow.difficulty,
            ttl_seconds=self._settings.pow.challenge_ttl_seconds,
            now=now,
        )

    def submit_contact(self, payload: ContactRequest, now: int | None = None) -> ContactResponse:
        """Validate honeypot, link count, and Proof-of-Work before sending email."""
        if payload.website_url.strip():
            raise SpamDetectedError("Unable to process submission.")

        urls = _URL_PATTERN.findall(payload.message)
        if len(urls) > self._settings.contact.max_urls:
            raise SpamDetectedError(
                f"Please include at most {self._settings.contact.max_urls} links in your message."
            )

        verify_solution(
            solution=payload.pow,
            secret=self._settings.pow.hmac_secret,
            expected_difficulty=self._settings.pow.difficulty,
            min_fill_seconds=self._settings.pow.min_fill_seconds,
            now=now,
        )

        self._mailer.send_contact_email(payload)
        return ContactResponse(
            status="sent",
            message="Thanks for reaching out! Your message has been delivered.",
        )
