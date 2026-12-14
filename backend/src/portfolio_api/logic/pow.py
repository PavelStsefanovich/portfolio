"""Stateless HMAC-signed SHA-256 Proof-of-Work challenge and verification."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time

from portfolio_api.data.models import PowChallengeResponse, PowSolution


class PowVerificationError(ValueError):
    """Base error raised when a Proof-of-Work solution fails verification."""


class ChallengeExpiredError(PowVerificationError):
    """Raised when the challenge TTL has elapsed."""


class SubmissionTooFastError(PowVerificationError):
    """Raised when the form is submitted faster than human fill time."""


def _challenge_payload(salt: str, issued_at: int, expires_at: int, difficulty: int) -> bytes:
    return f"{salt}:{issued_at}:{expires_at}:{difficulty}".encode()


def compute_pow_hash(
    salt: str,
    issued_at: int,
    expires_at: int,
    difficulty: int,
    nonce: int,
) -> str:
    """Compute canonical SHA-256 hex digest matching the browser Web Worker solver."""
    raw = f"{salt}:{issued_at}:{expires_at}:{difficulty}:{nonce}".encode()
    return hashlib.sha256(raw).hexdigest()


def sign_challenge(
    secret: str,
    salt: str,
    issued_at: int,
    expires_at: int,
    difficulty: int,
) -> str:
    """Sign challenge fields using HMAC-SHA256 so challenges require zero database state."""
    if not secret:
        raise ValueError("PoW HMAC secret must be configured.")
    return hmac.new(
        secret.encode("utf-8"),
        _challenge_payload(salt, issued_at, expires_at, difficulty),
        hashlib.sha256,
    ).hexdigest()


def create_challenge(
    secret: str,
    difficulty: int,
    ttl_seconds: int,
    now: int | None = None,
) -> PowChallengeResponse:
    """Generate a fresh stateless HMAC-signed Proof-of-Work challenge."""
    current_ts = int(time.time()) if now is None else now
    expires_ts = current_ts + ttl_seconds
    salt = secrets.token_hex(16)
    signature = sign_challenge(secret, salt, current_ts, expires_ts, difficulty)
    return PowChallengeResponse(
        salt=salt,
        issued_at=current_ts,
        expires_at=expires_ts,
        difficulty=difficulty,
        signature=signature,
    )


def verify_solution(
    solution: PowSolution,
    secret: str,
    expected_difficulty: int,
    min_fill_seconds: int,
    now: int | None = None,
) -> None:
    """Verify HMAC signature, expiry, minimum fill duration, and leading-zero SHA-256 hash."""
    if solution.difficulty != expected_difficulty:
        raise PowVerificationError("Verification difficulty mismatch.")

    expected_sig = sign_challenge(
        secret=secret,
        salt=solution.salt,
        issued_at=solution.issued_at,
        expires_at=solution.expires_at,
        difficulty=solution.difficulty,
    )
    if not hmac.compare_digest(expected_sig, solution.signature):
        raise PowVerificationError("Invalid verification challenge signature.")

    current_ts = int(time.time()) if now is None else now
    if solution.issued_at > current_ts + 5:
        raise PowVerificationError("Challenge timestamp is invalid.")
    if current_ts > solution.expires_at:
        raise ChallengeExpiredError(
            "Verification challenge expired. Please retry sending your message."
        )
    if current_ts - solution.issued_at < min_fill_seconds:
        raise SubmissionTooFastError(
            "Please take a moment to review your message before submitting."
        )

    digest = compute_pow_hash(
        salt=solution.salt,
        issued_at=solution.issued_at,
        expires_at=solution.expires_at,
        difficulty=solution.difficulty,
        nonce=solution.nonce,
    )
    if not digest.startswith("0" * expected_difficulty):
        raise PowVerificationError("Proof-of-Work verification failed.")
