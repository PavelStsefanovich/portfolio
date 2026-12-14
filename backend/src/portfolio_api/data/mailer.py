"""Contact email delivery adapters (Amazon SES and local offline dev logger)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from portfolio_api.data.models import TOPIC_LABELS, ContactRequest

logger = logging.getLogger(__name__)


class MailDeliveryError(RuntimeError):
    """Raised when the mail delivery backend fails."""


class ContactMailer(Protocol):
    """Interface for delivering validated contact submissions."""

    def send_contact_email(self, submission: ContactRequest) -> None:
        """Deliver a validated contact request."""
        ...


def format_contact_email(submission: ContactRequest) -> tuple[str, str]:
    """Build clean subject and plain-text email body from a validated submission."""
    topic_label = TOPIC_LABELS[submission.topic]
    subject = f"[pavel.stsefanovich.com] {topic_label} from {submission.name}"
    lines = [
        "New contact form submission from pavel.stsefanovich.com",
        "-" * 54,
        f"Name:    {submission.name}",
        f"Email:   {submission.email}",
        f"Topic:   {topic_label}",
        f"Company: {submission.company or '(not provided)'}",
        "-" * 54,
        "",
        submission.message,
        "",
    ]
    return subject, "\n".join(lines)


class SesContactMailer:
    """Delivers contact emails via Amazon SES with Reply-To set to the visitor."""

    def __init__(
        self,
        *,
        region: str,
        sender_email: str,
        recipient_email: str,
        ses_client: Any | None = None,
    ) -> None:
        if not recipient_email.strip():
            raise ValueError("PORTFOLIO_CONTACT__RECIPIENT_EMAIL must be configured for SES.")
        self._sender_email = sender_email.strip()
        self._recipient_email = recipient_email.strip()
        self._client = ses_client or boto3.client("ses", region_name=region)

    def send_contact_email(self, submission: ContactRequest) -> None:
        subject, body_text = format_contact_email(submission)
        try:
            self._client.send_email(
                Source=self._sender_email,
                Destination={"ToAddresses": [self._recipient_email]},
                ReplyToAddresses=[str(submission.email)],
                Message={
                    "Subject": {"Data": subject, "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": body_text, "Charset": "UTF-8"}},
                },
            )
        except (BotoCoreError, ClientError) as exc:
            logger.exception("SES send_email failed")
            raise MailDeliveryError("Unable to deliver message at this time.") from exc


class LocalContactMailer:
    """Offline dev mailer that appends validated submissions to a local JSONL file."""

    def __init__(self, output_path: Path) -> None:
        self._output_path = output_path

    def send_contact_email(self, submission: ContactRequest) -> None:
        subject, body_text = format_contact_email(submission)
        self._output_path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "received_at": datetime.now(UTC).isoformat(),
            "subject": subject,
            "name": submission.name,
            "email": str(submission.email),
            "topic": submission.topic,
            "company": submission.company,
            "message": submission.message,
        }
        with self._output_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
        logger.info("Local dev contact message recorded: %s\n%s", subject, body_text)
