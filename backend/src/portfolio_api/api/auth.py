"""Cloud-agnostic OIDC JWKS JWT verification and single-owner FastAPI guard."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import jwt
from fastapi import Depends, Header, HTTPException, status

from portfolio_api.config.settings import AppSettings, get_settings


class TokenVerificationError(Exception):
    """Raised when an incoming bearer JWT fails cryptographic or claim validation."""


@dataclass(frozen=True)
class OwnerPrincipal:
    """Authenticated owner identity."""

    mode: str
    email: str
    sub: str
    raw_claims: dict[str, Any] = field(default_factory=dict)


class OidcJwtVerifier:
    """Verify OIDC JWTs (Cognito ID tokens) against a provider's JWKS endpoint."""

    def __init__(
        self,
        *,
        issuer: str,
        audience: str | None = None,
        jwks_url: str | None = None,
        algorithms: tuple[str, ...] = ("RS256", "ES256"),
        jwk_client: Any | None = None,
    ) -> None:
        self._issuer = issuer.strip()
        self._audience = (audience or "").strip() or None
        self._jwks_url = (
            (jwks_url or "").strip() or f"{self._issuer.rstrip('/')}/.well-known/jwks.json"
        )
        self._algorithms = list(algorithms)
        self._jwk_client = jwk_client

    def _client(self) -> Any:
        if self._jwk_client is None:
            self._jwk_client = jwt.PyJWKClient(
                self._jwks_url,
                cache_keys=True,
                lifespan=300,
            )
        return self._jwk_client

    def _validate_audience(self, claims: dict[str, Any]) -> None:
        if not self._audience:
            return
        aud = claims.get("aud")
        if isinstance(aud, str) and aud == self._audience:
            return
        if isinstance(aud, list) and self._audience in aud:
            return
        if claims.get("token_use") == "access" and claims.get("client_id") == self._audience:
            return
        raise TokenVerificationError("Token audience does not match application.")

    def verify(self, token: str) -> dict[str, Any]:
        """Validate JWT signature via JWKS plus issuer, expiry, and subject."""
        try:
            signing_key = self._client().get_signing_key_from_jwt(token)
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=self._algorithms,
                issuer=self._issuer,
                options={"verify_aud": False, "require": ["exp", "iss", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise TokenVerificationError("Invalid or expired authentication token.") from exc

        self._validate_audience(claims)
        if not str(claims.get("sub") or "").strip():
            raise TokenVerificationError("Token subject claim is missing.")
        return claims


def build_token_verifier(settings: AppSettings) -> OidcJwtVerifier:
    """Create configured OIDC verifier from AppSettings."""
    issuer = settings.resolved_oidc_issuer()
    if not issuer:
        raise TokenVerificationError("OIDC issuer is not configured.")
    return OidcJwtVerifier(
        issuer=issuer,
        audience=settings.resolved_oidc_audience(),
        jwks_url=settings.resolved_oidc_jwks_url(),
    )


def require_owner(
    authorization: str | None = Header(default=None),
    x_dev_owner: str | None = Header(default=None),
    settings: AppSettings = Depends(get_settings),
) -> OwnerPrincipal:
    """Authenticate either local dev owner mode or verified Cognito OIDC owner JWT."""
    if (
        settings.environment == "dev"
        and settings.auth.allow_dev_auth_bypass
        and (x_dev_owner or "").strip().lower() == "true"
    ):
        return OwnerPrincipal(
            mode="dev",
            email=settings.auth.owner_email or "owner@example.com",
            sub="dev-owner",
        )

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing.",
        )

    try:
        claims = build_token_verifier(settings).verify(token)
    except TokenVerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    email = str(claims.get("email") or "").strip().lower()
    expected_email = settings.auth.owner_email.strip().lower()
    if not expected_email or email != expected_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner access required.",
        )

    return OwnerPrincipal(
        mode="oidc",
        email=email,
        sub=str(claims["sub"]),
        raw_claims=claims,
    )
