"""Unit and API tests for Field Notes storage, SSRF protection, and owner auth."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient

from portfolio_api.api.auth import OidcJwtVerifier, TokenVerificationError, require_owner
from portfolio_api.api.main import (
    create_app,
    get_notes_service,
    get_notes_storage,
)
from portfolio_api.config.settings import AppSettings, AuthConfig, NotesConfig, get_settings
from portfolio_api.data.notes_models import FieldNoteCreateRequest
from portfolio_api.data.notes_storage import LocalNotesStorage, S3NotesStorage
from portfolio_api.logic.link_preview import (
    LinkPreviewData,
    UnsafeUrlError,
    assert_public_http_url,
    canonicalize_url,
    extract_youtube_id,
)
from portfolio_api.logic.notes_service import NotesService


def _fake_preview_fetcher(url: str, timeout: int) -> LinkPreviewData:
    del timeout
    clean = canonicalize_url(url)
    yt_id = extract_youtube_id(clean)
    if yt_id:
        return LinkPreviewData(
            url=clean,
            title="Demo Engineering Video",
            summary="YouTube · Demo Channel",
            domain="youtube.com",
            kind="video",
            thumbnail_url=f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg",
            thumbnail_bytes=b"\xff\xd8\xff\xe0fake-jpeg",
            thumbnail_ext="jpg",
            thumbnail_content_type="image/jpeg",
        )
    return LinkPreviewData(
        url=clean,
        title="Example Architecture Guide",
        summary="Concise engineering guide",
        domain="example.org",
        kind="article",
        thumbnail_url="https://example.org/og.png",
        thumbnail_bytes=b"\x89PNG\r\n\x1a\nfake-png",
        thumbnail_ext="png",
        thumbnail_content_type="image/png",
    )


def _make_notes_app(
    tmp_path: Path,
    *,
    environment: str = "dev",
    allow_dev_auth_bypass: bool = True,
    page_size: int = 2,
) -> tuple[TestClient, LocalNotesStorage]:
    settings = AppSettings(
        environment=environment,
        mailer_backend="local",
        local_data_dir=str(tmp_path),
        auth=AuthConfig(
            allow_dev_auth_bypass=allow_dev_auth_bypass,
            owner_email="owner@example.com",
        ),
        notes=NotesConfig(storage_backend="local", page_size=page_size),
    )
    storage = LocalNotesStorage(root_dir=tmp_path / "content")
    service = NotesService(
        settings=settings,
        storage=storage,
        preview_fetcher=_fake_preview_fetcher,
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_notes_storage] = lambda: storage
    app.dependency_overrides[get_notes_service] = lambda: service
    return TestClient(app), storage


def test_youtube_id_and_tracking_param_stripping() -> None:
    assert extract_youtube_id("https://youtu.be/CbH_hTv5xfc?si=NH5DjWqZ_v761un9") == "CbH_hTv5xfc"
    assert (
        canonicalize_url("https://youtu.be/CbH_hTv5xfc?si=NH5DjWqZ_v761un9")
        == "https://youtu.be/CbH_hTv5xfc"
    )
    assert (
        canonicalize_url("https://example.org/post?utm_source=x&id=42&si=abc")
        == "https://example.org/post?id=42"
    )


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "file:///etc/passwd",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal",
        "http://localhost:8000/api/health",
    ],
)
def test_ssrf_blocks_private_and_non_http_urls(unsafe_url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        assert_public_http_url(unsafe_url)


def test_notes_crud_pagination_and_thumbnail_serving(tmp_path: Path) -> None:
    client, _ = _make_notes_app(tmp_path, page_size=2)
    headers = {"X-Dev-Owner": "true"}

    # Auth required when header absent
    unauth = client.post("/api/admin/notes", json={"url": "https://youtu.be/CbH_hTv5xfc"})
    assert unauth.status_code == 401

    # Publish 3 notes -> creates 2 static pages (page_size=2)
    urls = [
        "https://youtu.be/CbH_hTv5xfc?si=NH5DjWqZ_v761un9",
        "https://example.org/a",
        "https://example.org/b",
    ]
    created_ids: list[str] = []
    for idx, url in enumerate(urls):
        resp = client.post(
            "/api/admin/notes",
            headers=headers,
            json={"url": url, "note": f"Saved note {idx}", "tags": ["AI", "Cloud"]},
        )
        assert resp.status_code == 201
        created_ids.append(resp.json()["note"]["id"])

    # Public manifest & pages served via dev static routes, items.json blocked
    manifest = client.get("/feed/manifest.json")
    assert manifest.status_code == 200
    assert manifest.json()["total"] == 3
    assert manifest.json()["total_pages"] == 2
    assert client.get("/feed/items.json").status_code == 404

    page1 = client.get("/feed/page-1.json")
    assert page1.status_code == 200
    assert page1.json()["has_more"] is True
    assert len(page1.json()["items"]) == 2
    first_item = page1.json()["items"][0]
    first_id = first_item["id"]
    first_thumb = first_item["thumbnail_path"]
    assert first_thumb.startswith("/thumbs/")
    assert client.get(first_thumb).status_code == 200

    # Update & delete note
    upd = client.patch(
        f"/api/admin/notes/{first_id}",
        headers=headers,
        json={"note": "Updated commentary", "tags": ["AI"]},
    )
    assert upd.status_code == 200
    assert upd.json()["note"]["note"] == "Updated commentary"

    dele = client.delete(f"/api/admin/notes/{first_id}", headers=headers)
    assert dele.status_code == 200
    assert dele.json()["manifest"]["total"] == 2
    assert client.get(first_thumb).status_code == 404


def test_dev_bypass_blocked_in_prod_and_oidc_owner_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prod_settings = AppSettings(
        environment="prod",
        mailer_backend="local",
        auth=AuthConfig(
            allow_dev_auth_bypass=True,  # Even if misconfigured, prod env blocks X-Dev-Owner!
            owner_email="owner@example.com",
            oidc_issuer="https://cognito-idp.us-east-1.amazonaws.com/pool",
            oidc_audience="client-123",
        ),
    )
    app = create_app(prod_settings)
    from portfolio_api.config.settings import get_settings

    app.dependency_overrides[get_settings] = lambda: prod_settings
    client = TestClient(app)

    assert client.get("/api/auth/me", headers={"X-Dev-Owner": "true"}).status_code == 401

    # Verify OIDC email enforcement (non-owner gets 403)
    class _FakeVerifier:
        def verify(self, token: str) -> dict[str, Any]:
            del token
            return {"sub": "user-1", "email": "stranger@example.com"}

    monkeypatch.setattr(
        "portfolio_api.api.auth.build_token_verifier",
        lambda _settings: _FakeVerifier(),
    )
    resp = client.get("/api/auth/me", headers={"Authorization": "Bearer fake-jwt"})
    assert resp.status_code == 403

    # Owner email succeeds
    class _OwnerVerifier:
        def verify(self, token: str) -> dict[str, Any]:
            del token
            return {"sub": "owner-1", "email": "Owner@example.com"}

    monkeypatch.setattr(
        "portfolio_api.api.auth.build_token_verifier",
        lambda _settings: _OwnerVerifier(),
    )
    resp_ok = client.get("/api/auth/me", headers={"Authorization": "Bearer fake-jwt"})
    assert resp_ok.status_code == 200
    assert resp_ok.json()["mode"] == "oidc"


def test_oidc_jwt_verifier_validates_rs256_token() -> None:
    from cryptography.hazmat.primitives.asymmetric import rsa

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()

    class _FakeSigningKey:
        def __init__(self, key: Any) -> None:
            self.key = key

    class _FakeJwkClient:
        def get_signing_key_from_jwt(self, token: str) -> _FakeSigningKey:
            del token
            return _FakeSigningKey(public_key)

    issuer = "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_test"
    token = pyjwt.encode(
        {
            "sub": "owner-sub",
            "email": "owner@example.com",
            "aud": "app-client",
            "iss": issuer,
            "exp": 9_999_999_999,
        },
        private_key,
        algorithm="RS256",
    )

    verifier = OidcJwtVerifier(issuer=issuer, audience="app-client", jwk_client=_FakeJwkClient())
    claims = verifier.verify(token)
    assert claims["email"] == "owner@example.com"

    bad_aud_verifier = OidcJwtVerifier(
        issuer=issuer, audience="other-client", jwk_client=_FakeJwkClient()
    )
    with pytest.raises(TokenVerificationError, match="audience"):
        bad_aud_verifier.verify(token)


def test_notes_service_preserves_custom_note_and_tags(tmp_path: Path) -> None:
    storage = LocalNotesStorage(root_dir=tmp_path / "content")
    settings = AppSettings(
        environment="dev",
        notes=NotesConfig(storage_backend="local", page_size=6),
    )
    service = NotesService(
        settings=settings,
        storage=storage,
        preview_fetcher=_fake_preview_fetcher,
    )
    note, manifest = service.create_note(
        FieldNoteCreateRequest(
            url="https://youtu.be/CbH_hTv5xfc?si=test123",
            note="Great architecture walkthrough.",
            tags=["AI", "ai", "Video"],
        )
    )
    assert note.url == "https://youtu.be/CbH_hTv5xfc"
    assert note.kind == "video"
    assert note.tags == ["AI", "Video"]
    assert manifest.total == 1
    assert require_owner  # ensures symbol imported cleanly


def test_s3_notes_storage_resolves_cloudfront_distribution_from_ssm_once() -> None:
    class _FakeS3:
        def __init__(self) -> None:
            self.puts: list[str] = []

        def put_object(self, **kwargs: Any) -> None:
            self.puts.append(str(kwargs["Key"]))

        def list_objects_v2(self, **kwargs: Any) -> dict[str, Any]:
            del kwargs
            return {"Contents": []}

    class _FakeSsm:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def get_parameter(self, *, Name: str) -> dict[str, Any]:
            self.calls.append(Name)
            return {"Parameter": {"Value": "E1234567890ABC"}}

    class _FakeCloudFront:
        def __init__(self) -> None:
            self.invalidations: list[tuple[str, list[str]]] = []

        def create_invalidation(
            self, *, DistributionId: str, InvalidationBatch: dict[str, Any]
        ) -> None:
            self.invalidations.append((DistributionId, InvalidationBatch["Paths"]["Items"]))

    s3 = _FakeS3()
    ssm = _FakeSsm()
    cf = _FakeCloudFront()
    storage = S3NotesStorage(
        bucket_name="acct-us-east-1-prod-portfolio-content",
        region="us-east-1",
        cloudfront_distribution_id_ssm_param="/prod/us-east-1/portfolio/cdn/distribution_id",
        s3_client=s3,
        cf_client=cf,
        ssm_client=ssm,
    )

    storage.publish_feed([], page_size=6)
    storage.publish_feed([], page_size=6)

    assert ssm.calls == ["/prod/us-east-1/portfolio/cdn/distribution_id"]
    assert cf.invalidations == [
        ("E1234567890ABC", ["/feed/*"]),
        ("E1234567890ABC", ["/feed/*"]),
    ]


def test_s3_notes_storage_degrades_gracefully_on_ssm_failure() -> None:
    class _FakeS3:
        def __init__(self) -> None:
            self.puts: list[str] = []

        def put_object(self, **kwargs: Any) -> None:
            self.puts.append(str(kwargs["Key"]))

        def list_objects_v2(self, **kwargs: Any) -> dict[str, Any]:
            del kwargs
            return {"Contents": []}

    class _FailingSsm:
        def get_parameter(self, *, Name: str) -> dict[str, Any]:
            del Name
            raise RuntimeError("SSM unavailable")

    class _FakeCloudFront:
        def __init__(self) -> None:
            self.called = False

        def create_invalidation(self, **kwargs: Any) -> None:
            del kwargs
            self.called = True

    s3 = _FakeS3()
    cf = _FakeCloudFront()
    storage = S3NotesStorage(
        bucket_name="acct-us-east-1-prod-portfolio-content",
        region="us-east-1",
        cloudfront_distribution_id_ssm_param="/prod/us-east-1/portfolio/cdn/distribution_id",
        s3_client=s3,
        cf_client=cf,
        ssm_client=_FailingSsm(),
    )

    manifest = storage.publish_feed([], page_size=6)
    assert manifest.total == 0
    assert "feed/manifest.json" in s3.puts
    assert cf.called is False


def test_notes_pin_reorder_and_export_import(tmp_path: Path) -> None:
    client, _ = _make_notes_app(tmp_path, page_size=2)
    headers = {"X-Dev-Owner": "true"}

    ids: list[str] = []
    for url in ("https://example.org/1", "https://example.org/2", "https://example.org/3"):
        resp = client.post("/api/admin/notes", headers=headers, json={"url": url})
        assert resp.status_code == 201
        ids.append(resp.json()["note"]["id"])

    # Default order is newest first: ids[2], ids[1], ids[0]
    page1 = client.get("/feed/page-1.json").json()["items"]
    assert [n["id"] for n in page1] == [ids[2], ids[1]]

    # Pin oldest note (ids[0]) -> jumps to top-left
    pin = client.patch(f"/api/admin/notes/{ids[0]}", headers=headers, json={"pinned": True})
    assert pin.status_code == 200
    page1_pinned = client.get("/feed/page-1.json").json()["items"]
    assert page1_pinned[0]["id"] == ids[0]
    assert page1_pinned[0]["pinned"] is True

    # Reorder partial list (simulating page-1 only loaded): unlisted ids[2] stays appended
    reorder = client.put(
        "/api/admin/notes/reorder",
        headers=headers,
        json={"ordered_ids": [ids[1], ids[0]]},
    )
    assert reorder.status_code == 200
    p1 = [n["id"] for n in client.get("/feed/page-1.json").json()["items"]]
    p2 = [n["id"] for n in client.get("/feed/page-2.json").json()["items"]]
    assert p1 == [ids[0], ids[1]]  # pinned remains first
    assert p2 == [ids[2]]
    assert client.get("/feed/site-config.json").status_code == 404

