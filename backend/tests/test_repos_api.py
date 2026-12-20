"""Unit and API tests for Featured Repositories CRUD, pinning, reorder, and import/export."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from portfolio_api.api.main import (
    create_app,
    get_notes_service,
    get_notes_storage,
    get_repos_service,
)
from portfolio_api.config.settings import AppSettings, AuthConfig, NotesConfig, get_settings
from portfolio_api.data.notes_storage import LocalNotesStorage
from portfolio_api.logic.link_preview import LinkPreviewData, canonicalize_url
from portfolio_api.logic.notes_service import NotesService
from portfolio_api.logic.repos_service import ReposService


def _fake_preview(url: str, timeout: int) -> LinkPreviewData:
    del timeout
    clean = canonicalize_url(url)
    return LinkPreviewData(
        url=clean,
        title="Sample Note",
        summary="Summary",
        domain="example.org",
        kind="article",
    )


def _make_app(tmp_path: Path) -> tuple[TestClient, LocalNotesStorage]:
    settings = AppSettings(
        environment="dev",
        mailer_backend="local",
        local_data_dir=str(tmp_path),
        auth=AuthConfig(allow_dev_auth_bypass=True, owner_email="owner@example.com"),
        notes=NotesConfig(storage_backend="local", page_size=2),
    )
    storage = LocalNotesStorage(root_dir=tmp_path / "content")
    notes_service = NotesService(
        settings=settings, storage=storage, preview_fetcher=_fake_preview
    )
    repos_service = ReposService(settings=settings, storage=storage)
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_notes_storage] = lambda: storage
    app.dependency_overrides[get_notes_service] = lambda: notes_service
    app.dependency_overrides[get_repos_service] = lambda: repos_service
    return TestClient(app), storage


def test_repos_crud_pin_reorder_and_manifest_preservation(tmp_path: Path) -> None:
    client, _ = _make_app(tmp_path)
    headers = {"X-Dev-Owner": "true"}

    # Unauthenticated mutation rejected
    unauth = client.post(
        "/api/admin/repos",
        json={
            "name": "secret-repo",
            "language": "Go",
            "description": "desc",
            "url": "https://github.com/example/secret-repo",
        },
    )
    assert unauth.status_code == 401

    # Add a new unpinned repo -> appears first (newest top-left)
    created = client.post(
        "/api/admin/repos",
        headers=headers,
        json={
            "name": "alpha-repo",
            "language": "Rust",
            "description": "Fast CLI tool",
            "url": "https://github.com/example/alpha-repo",
            "icon": "code",
            "highlights": ["Rust", "rust", "CLI"],
        },
    )
    assert created.status_code == 201
    new_repo = created.json()["repo"]
    assert new_repo["highlights"] == ["Rust", "CLI"]
    manifest = created.json()["manifest"]
    assert manifest["repos"][0]["id"] == new_repo["id"]
    assert len(manifest["repos"]) == 5

    # Direct access to /feed/repos.json is blocked (matches CloudFront feed guard)
    assert client.get("/feed/repos.json").status_code == 404

    # Pin the oldest default repo ("lib_powershell") -> jumps to index 0
    pin_resp = client.patch(
        "/api/admin/repos/lib_powershell",
        headers=headers,
        json={"pinned": True},
    )
    assert pin_resp.status_code == 200
    assert pin_resp.json()["manifest"]["repos"][0]["id"] == "lib_powershell"
    assert pin_resp.json()["manifest"]["repos"][0]["pinned"] is True

    # Reorder attempts putting unpinned before pinned -> backend enforces pinned-first
    reorder_resp = client.put(
        "/api/admin/repos/reorder",
        headers=headers,
        json={"ordered_ids": ["portfolio", "lib_powershell", "cloud-foundation"]},
    )
    assert reorder_resp.status_code == 200
    reordered_ids = [r["id"] for r in reorder_resp.json()["manifest"]["repos"]]
    assert reordered_ids[0] == "lib_powershell"
    assert reordered_ids[1:3] == ["portfolio", "cloud-foundation"]

    # Invalid ID rejected with 400
    bad_reorder = client.put(
        "/api/admin/repos/reorder",
        headers=headers,
        json={"ordered_ids": ["nonexistent"]},
    )
    assert bad_reorder.status_code == 400

    # Publishing a Field Note preserves manifest["repos"]
    note_resp = client.post(
        "/api/admin/notes",
        headers=headers,
        json={"url": "https://example.org/post", "note": "Check repos kept"},
    )
    assert note_resp.status_code == 201
    public_manifest = client.get("/feed/manifest.json")
    assert public_manifest.status_code == 200
    assert public_manifest.json()["total"] == 1
    assert [r["id"] for r in public_manifest.json()["repos"]] == reordered_ids

    # Unpin returns lib_powershell back to its created_at descending slot among unpinned
    unpin_resp = client.patch(
        "/api/admin/repos/lib_powershell",
        headers=headers,
        json={"pinned": False},
    )
    assert unpin_resp.status_code == 200
    unpinned_ids = [r["id"] for r in unpin_resp.json()["manifest"]["repos"]]
    assert unpinned_ids[-1] == "lib_powershell"

    # Delete new repo
    del_resp = client.delete(f"/api/admin/repos/{new_repo['id']}", headers=headers)
    assert del_resp.status_code == 200
    assert len(del_resp.json()["manifest"]["repos"]) == 4
    assert client.get("/feed/site-config.json").status_code == 404
