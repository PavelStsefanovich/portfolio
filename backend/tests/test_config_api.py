"""Unit and API tests for Profile editing and aggregated portfolio config export/import."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from portfolio_api.api.main import (
    create_app,
    get_config_service,
    get_craft_service,
    get_notes_service,
    get_notes_storage,
    get_profile_service,
    get_repos_service,
)
from portfolio_api.config.settings import AppSettings, AuthConfig, NotesConfig, get_settings
from portfolio_api.data.notes_storage import LocalNotesStorage
from portfolio_api.logic.config_service import ConfigService
from portfolio_api.logic.craft_service import CraftService
from portfolio_api.logic.link_preview import LinkPreviewData, canonicalize_url
from portfolio_api.logic.notes_service import NotesService
from portfolio_api.logic.profile_service import ProfileService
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
        notes=NotesConfig(storage_backend="local", page_size=4),
    )
    storage = LocalNotesStorage(root_dir=tmp_path / "content")
    notes_service = NotesService(
        settings=settings, storage=storage, preview_fetcher=_fake_preview
    )
    repos_service = ReposService(settings=settings, storage=storage)
    craft_service = CraftService(settings=settings, storage=storage)
    profile_service = ProfileService(settings=settings, storage=storage)
    config_service = ConfigService(
        settings=settings,
        storage=storage,
        notes_service=notes_service,
        repos_service=repos_service,
        craft_service=craft_service,
        profile_service=profile_service,
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_notes_storage] = lambda: storage
    app.dependency_overrides[get_notes_service] = lambda: notes_service
    app.dependency_overrides[get_repos_service] = lambda: repos_service
    app.dependency_overrides[get_craft_service] = lambda: craft_service
    app.dependency_overrides[get_profile_service] = lambda: profile_service
    app.dependency_overrides[get_config_service] = lambda: config_service
    return TestClient(app)


def test_profile_and_aggregated_config_export_import(tmp_path: Path) -> None:
    client = _make_app(tmp_path)
    headers = {"X-Dev-Owner": "true"}

    # Auth required
    assert client.get("/api/admin/config/export").status_code == 401
    assert client.post("/api/admin/config/import", json={"mode": "merge"}).status_code == 401

    # Export returns defaults when storage is empty
    initial = client.get("/api/admin/config/export", headers=headers)
    assert initial.status_code == 200
    bundle = initial.json()
    assert bundle["kind"] == "portfolio-config"
    assert bundle["version"] == 1
    assert set(bundle["profile"].keys()) == {
        "name",
        "domain",
        "city",
        "location",
        "roleLine",
        "bio",
        "experienceTagline",
        "githubUrl",
        "linkedinUrl",
    }
    assert len(bundle["craft"]) == 4
    assert len(bundle["repos"]) == 4
    assert bundle["notes"] == []

    # Update profile directly
    updated_profile = {**bundle["profile"], "city": "Denver, CO", "bio": "Updated bio line."}
    prof_resp = client.put("/api/admin/profile", headers=headers, json=updated_profile)
    assert prof_resp.status_code == 200
    assert prof_resp.json()["profile"]["city"] == "Denver, CO"
    assert client.get("/feed/site-config.json").status_code == 404
    assert client.get("/feed/manifest.json").json()["profile"]["city"] == "Denver, CO"

    # Full replace import updates profile, craft, repos, and notes atomically
    new_craft = [
        {"tag": "AI", "tone": "sky", "summary": "New AI summary"},
        {"tag": "IaC", "tone": "indigo", "summary": "New IaC summary"},
        {"tag": "Sec", "tone": "emerald", "summary": "New Sec summary"},
        {"tag": "Ops", "tone": "amber", "summary": "New Ops summary"},
    ]
    imp_resp = client.post(
        "/api/admin/config/import",
        headers=headers,
        json={
            "mode": "replace",
            "profile": {**updated_profile, "roleLine": "Principal Cloud Architect"},
            "craft": new_craft,
            "repos": [
                {
                    "name": "unpinned-repo",
                    "language": "Python",
                    "description": "Unpinned",
                    "url": "https://github.com/example/unpinned",
                    "pinned": False,
                },
                {
                    "name": "pinned-repo",
                    "language": "Go",
                    "description": "Pinned",
                    "url": "https://github.com/example/pinned",
                    "pinned": True,
                },
            ],
            "notes": [
                {
                    "url": "https://example.org/n1",
                    "title": "Note 1",
                    "note": "First",
                    "tags": ["AI"],
                    "pinned": False,
                },
                {
                    "url": "https://example.org/n2",
                    "title": "Note 2",
                    "note": "Pinned note",
                    "tags": ["Cloud"],
                    "pinned": True,
                },
            ],
        },
    )
    assert imp_resp.status_code == 200
    result = imp_resp.json()
    assert result["profile_updated"] is True
    assert result["craft_updated"] is True
    assert (result["repos_added"], result["repos_skipped"]) == (2, 0)
    assert (result["notes_added"], result["notes_skipped"]) == (2, 0)

    manifest = client.get("/feed/manifest.json").json()
    assert manifest["profile"]["roleLine"] == "Principal Cloud Architect"
    assert manifest["craft"] == new_craft
    assert [r["name"] for r in manifest["repos"]] == ["pinned-repo", "unpinned-repo"]
    page1 = client.get("/feed/page-1.json").json()["items"]
    assert [n["url"] for n in page1] == ["https://example.org/n2", "https://example.org/n1"]
