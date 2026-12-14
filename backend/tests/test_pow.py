"""Unit tests for stateless HMAC-signed SHA-256 Proof-of-Work."""

import pytest

from portfolio_api.data.models import PowSolution
from portfolio_api.logic.pow import (
    ChallengeExpiredError,
    PowVerificationError,
    SubmissionTooFastError,
    compute_pow_hash,
    create_challenge,
    verify_solution,
)

SECRET = "unit-test-hmac-secret"


def _solve(
    salt: str, issued_at: int, expires_at: int, difficulty: int, signature: str
) -> PowSolution:
    prefix = "0" * difficulty
    nonce = 0
    while True:
        if compute_pow_hash(salt, issued_at, expires_at, difficulty, nonce).startswith(prefix):
            return PowSolution(
                salt=salt,
                issued_at=issued_at,
                expires_at=expires_at,
                difficulty=difficulty,
                signature=signature,
                nonce=nonce,
            )
        nonce += 1


def test_valid_pow_solution_verifies() -> None:
    issued = 1_700_000_000
    challenge = create_challenge(secret=SECRET, difficulty=2, ttl_seconds=300, now=issued)
    solution = _solve(
        challenge.salt,
        challenge.issued_at,
        challenge.expires_at,
        challenge.difficulty,
        challenge.signature,
    )
    verify_solution(
        solution=solution,
        secret=SECRET,
        expected_difficulty=2,
        min_fill_seconds=2,
        now=issued + 5,
    )


def test_tampered_signature_rejected() -> None:
    issued = 1_700_000_000
    challenge = create_challenge(secret=SECRET, difficulty=2, ttl_seconds=300, now=issued)
    solution = _solve(
        challenge.salt,
        challenge.issued_at,
        challenge.expires_at,
        challenge.difficulty,
        "0" * 64,
    )
    with pytest.raises(PowVerificationError, match="signature"):
        verify_solution(solution, SECRET, expected_difficulty=2, min_fill_seconds=2, now=issued + 5)


def test_wrong_difficulty_rejected() -> None:
    issued = 1_700_000_000
    challenge = create_challenge(secret=SECRET, difficulty=1, ttl_seconds=300, now=issued)
    solution = _solve(
        challenge.salt,
        challenge.issued_at,
        challenge.expires_at,
        challenge.difficulty,
        challenge.signature,
    )
    with pytest.raises(PowVerificationError, match="difficulty"):
        verify_solution(solution, SECRET, expected_difficulty=3, min_fill_seconds=2, now=issued + 5)


def test_expired_challenge_rejected() -> None:
    issued = 1_700_000_000
    challenge = create_challenge(secret=SECRET, difficulty=2, ttl_seconds=60, now=issued)
    solution = _solve(
        challenge.salt,
        challenge.issued_at,
        challenge.expires_at,
        challenge.difficulty,
        challenge.signature,
    )
    with pytest.raises(ChallengeExpiredError, match="expired"):
        verify_solution(
            solution, SECRET, expected_difficulty=2, min_fill_seconds=2, now=issued + 61
        )


def test_submission_too_fast_rejected() -> None:
    issued = 1_700_000_000
    challenge = create_challenge(secret=SECRET, difficulty=2, ttl_seconds=300, now=issued)
    solution = _solve(
        challenge.salt,
        challenge.issued_at,
        challenge.expires_at,
        challenge.difficulty,
        challenge.signature,
    )
    with pytest.raises(SubmissionTooFastError, match="review"):
        verify_solution(
            solution, SECRET, expected_difficulty=2, min_fill_seconds=3, now=issued + 1
        )


def test_invalid_nonce_rejected() -> None:
    issued = 1_700_000_000
    challenge = create_challenge(secret=SECRET, difficulty=4, ttl_seconds=300, now=issued)
    # Find a nonce guaranteed not to start with 0000
    bad_nonce = 0
    while compute_pow_hash(
        challenge.salt, challenge.issued_at, challenge.expires_at, 4, bad_nonce
    ).startswith("0000"):
        bad_nonce += 1
    bad_solution = PowSolution(
        salt=challenge.salt,
        issued_at=challenge.issued_at,
        expires_at=challenge.expires_at,
        difficulty=4,
        signature=challenge.signature,
        nonce=bad_nonce,
    )
    with pytest.raises(PowVerificationError, match="Proof-of-Work"):
        verify_solution(
            bad_solution, SECRET, expected_difficulty=4, min_fill_seconds=2, now=issued + 5
        )
