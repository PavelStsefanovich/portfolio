"""Unit and API tests for editing the 4-item Current Craft Bento card."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from portfolio_api.api.main import (
    create_app,
    get_craft_service,
    get_notes_service,
    get_notes_storage,
    get_repos_service,
)
from portfolio_api.config.settings import AppSettings, AuthConfig, NotesConfig, get_settings
from portfolio_api.data.notes_storage import LocalNotesStorage
from portfolio_api.logic.craft_service import CraftService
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


def _make_app(tmp_path: Path) -> TestClient:
    settings = AppSettings(
        environment="dev",
        mailer_backend="local",
        local_data_dir=str(tmp_path),
        auth=AuthConfig(allow_dev_auth_bypass=True, owner_email="owner@example.com"),
        notes=NotesConfig(storage_backend="local", page_size=2),
    )
    storage = LocalNotesStorage(root_dir=tmp_path / "content")
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_notes_storage] = lambda: storage
    app.dependency_overrides[get_notes_service] = lambda: NotesService(
        settings=settings, storage=storage, preview_fetcher=_fake_preview
    )
    app.dependency_overrides[get_repos_service] = lambda: ReposService(
        settings=settings, storage=storage
    )
    app.dependency_overrides[get_craft_service] = lambda: CraftService(
        settings=settings, storage=storage
    )
    return TestClient(app)


def test_craft_update_requires_auth_and_exactly_four_items(tmp_path: Path) -> None:
    client = _make_app(tmp_path)
    headers = {"X-Dev-Owner": "true"}

    four_items = [
        {"tag": "AI", "tone": "sky", "summary": "Bedrock & MCP agents"},
        {"tag": "IaC", "tone": "indigo", "summary": "OpenTofu & Pulumi"},
        {"tag": "Sec", "tone": "emerald", "summary": "GovCloud & FedRAMP"},
        {"tag": "Ops", "tone": "amber", "summary": "EKS & ARM64 Lambda"},
    ]

    assert client.put("/api/admin/craft", json={"items": four_items}).status_code == 401
    assert (
        client.put(
            "/api/admin/craft",
            headers=headers,
            json={"items": four_items[:3]},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/admin/craft",
            headers=headers,
            json={"items": [*four_items, four_items[0]]},
        ).status_code
        == 422
    )

    resp = client.put("/api/admin/craft", headers=headers, json={"items": four_items})
    assert resp.status_code == 200
    assert resp.json()["craft"] == four_items
    assert resp.json()["manifest"]["craft"] == four_items

    # Direct access to /feed/craft.json is blocked (matches CloudFront feed guard)
    assert client.get("/feed/craft.json").status_code == 404

    # Subsequent Field Note and Featured Repo publishes preserve manifest["craft"]
    assert (
        client.post(
            "/api/admin/notes",
            headers=headers,
            json={"url": "https://example.org/post"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/admin/repos",
            headers=headers,
            json={
                "name": "demo-repo",
                "language": "Python",
                "description": "Demo repo",
                "url": "https://github.com/example/demo-repo",
            },
        ).status_code
        == 201
    )

    manifest = client.get("/feed/manifest.json")
    assert manifest.status_code == 200
    assert manifest.json()["craft"] == four_items
    assert manifest.json()["total"] == 1
    assert len(manifest.json()["repos"]) == 5
