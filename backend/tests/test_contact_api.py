"""API and mailer tests for the portfolio Contact API."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from portfolio_api.api.main import create_app, get_contact_service
from portfolio_api.config.settings import AppSettings, ContactConfig, PowConfig
from portfolio_api.data.mailer import LocalContactMailer, SesContactMailer
from portfolio_api.data.models import ContactRequest, PowSolution
from portfolio_api.logic.contact_service import ContactService
from portfolio_api.logic.pow import compute_pow_hash


def _make_settings() -> AppSettings:
    return AppSettings(
        environment="dev",
        mailer_backend="local",
        contact=ContactConfig(
            sender_email="noreply@stsefanovich.com",
            recipient_email="owner@example.com",
            max_urls=2,
        ),
        pow=PowConfig(
            difficulty=2,
            min_fill_seconds=0,
            challenge_ttl_seconds=300,
            hmac_secret="test-secret-for-api-suite",
        ),
    )


def _solve_challenge(challenge: dict[str, Any]) -> dict[str, Any]:
    nonce = 0
    prefix = "0" * challenge["difficulty"]
    while True:
        digest = compute_pow_hash(
            challenge["salt"],
            challenge["issued_at"],
            challenge["expires_at"],
            challenge["difficulty"],
            nonce,
        )
        if digest.startswith(prefix):
            return {**challenge, "nonce": nonce}
        nonce += 1


def _build_client(tmp_path: Path) -> tuple[TestClient, Path]:
    settings = _make_settings()
    log_path = tmp_path / "contact-messages.jsonl"
    mailer = LocalContactMailer(output_path=log_path)
    service = ContactService(settings=settings, mailer=mailer)

    app = create_app(settings)
    app.dependency_overrides[get_contact_service] = lambda: service
    return TestClient(app), log_path


def test_health_endpoint(tmp_path: Path) -> None:
    client, _ = _build_client(tmp_path)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "environment": "dev"}


def test_challenge_and_valid_contact_submission(tmp_path: Path) -> None:
    client, log_path = _build_client(tmp_path)
    chal_resp = client.get("/api/contact/challenge")
    assert chal_resp.status_code == 200
    assert chal_resp.headers["cache-control"] == "no-store"

    pow_solution = _solve_challenge(chal_resp.json())
    payload = {
        "name": "Alex Rivera",
        "email": "visitor@example.com",
        "topic": "recruiting",
        "company": "Acme Cloud Corp",
        "message": "Hi Pavel, reaching out regarding a Staff Platform Engineering role.",
        "website_url": "",
        "pow": pow_solution,
    }
    resp = client.post("/api/contact", json=payload)
    assert resp.status_code == 200
    assert resp.json()["status"] == "sent"

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    saved = json.loads(lines[0])
    assert saved["email"] == "visitor@example.com"
    assert saved["company"] == "Acme Cloud Corp"


def test_honeypot_blocks_submission(tmp_path: Path) -> None:
    client, log_path = _build_client(tmp_path)
    pow_solution = _solve_challenge(client.get("/api/contact/challenge").json())

    resp = client.post(
        "/api/contact",
        json={
            "name": "Bot User",
            "email": "bot@example.com",
            "topic": "general",
            "company": "",
            "message": "Automated marketing message that should fail honeypot check.",
            "website_url": "https://spam.example.com",
            "pow": pow_solution,
        },
    )
    assert resp.status_code == 400
    assert not log_path.exists()


def test_company_required_for_recruiting_and_consulting(tmp_path: Path) -> None:
    client, _ = _build_client(tmp_path)
    pow_solution = _solve_challenge(client.get("/api/contact/challenge").json())

    resp = client.post(
        "/api/contact",
        json={
            "name": "Jordan Lee",
            "email": "jordan@example.com",
            "topic": "consulting",
            "company": "   ",
            "message": "Looking for cloud architecture guidance on a new AWS workload.",
            "website_url": "",
            "pow": pow_solution,
        },
    )
    assert resp.status_code == 422


def test_company_optional_for_open_source(tmp_path: Path) -> None:
    client, _ = _build_client(tmp_path)
    pow_solution = _solve_challenge(client.get("/api/contact/challenge").json())

    resp = client.post(
        "/api/contact",
        json={
            "name": "Sam Chen",
            "email": "sam@example.com",
            "topic": "open_source",
            "company": "",
            "message": "Really enjoyed reading your cloud-foundation Terragrunt setup!",
            "website_url": "",
            "pow": pow_solution,
        },
    )
    assert resp.status_code == 200


def test_excessive_urls_rejected_as_spam(tmp_path: Path) -> None:
    client, _ = _build_client(tmp_path)
    pow_solution = _solve_challenge(client.get("/api/contact/challenge").json())

    resp = client.post(
        "/api/contact",
        json={
            "name": "Link Spammer",
            "email": "spam@example.com",
            "topic": "general",
            "company": "",
            "message": "Check https://a.example.com and https://b.example.com and https://c.example.com!",
            "website_url": "",
            "pow": pow_solution,
        },
    )
    assert resp.status_code == 400
    assert "at most 2 links" in resp.json()["detail"]


def test_ses_mailer_sets_reply_to_and_formatted_body() -> None:
    captured: list[dict[str, Any]] = []

    class _FakeSesClient:
        def send_email(self, **kwargs: Any) -> dict[str, str]:
            captured.append(kwargs)
            return {"MessageId": "fake-msg-id"}

    mailer = SesContactMailer(
        region="us-east-1",
        sender_email="noreply@stsefanovich.com",
        recipient_email="owner@example.com",
        ses_client=_FakeSesClient(),
    )
    req = ContactRequest(
        name="Taylor Kim",
        email="taylor@example.com",
        topic="recruiting",
        company="CloudScale Inc",
        message="Would love to schedule an introductory chat about a Principal DevOps role.",
        website_url="",
        pow=PowSolution(
            salt="a" * 16,
            issued_at=1_700_000_000,
            expires_at=1_700_000_300,
            difficulty=2,
            signature="b" * 32,
            nonce=1,
        ),
    )
    mailer.send_contact_email(req)

    assert len(captured) == 1
    call = captured[0]
    assert call["Source"] == "noreply@stsefanovich.com"
    assert call["Destination"] == {"ToAddresses": ["owner@example.com"]}
    assert call["ReplyToAddresses"] == ["taylor@example.com"]
    assert "CloudScale Inc" in call["Message"]["Body"]["Text"]["Data"]
    assert "Role / Recruiting Inquiry" in call["Message"]["Subject"]["Data"]
