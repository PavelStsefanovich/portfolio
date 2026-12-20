"""Unit tests for portable Field Notes export, import, seed, and dev/prod sync CLI."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import pytest
from botocore.exceptions import ClientError

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.notes_storage import LocalNotesStorage
from portfolio_api.logic.link_preview import LinkPreviewData, canonicalize_url, extract_youtube_id
from scripts import notes_io


class _FakeS3:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        del Bucket
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "Not found"}}, "GetObject")
        body, ctype = self.objects[Key]
        return {"Body": io.BytesIO(body), "ContentType": ctype}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, **kwargs: Any) -> None:
        del Bucket
        self.objects[Key] = (Body, str(kwargs.get("ContentType", "application/octet-stream")))

    def list_objects_v2(self, *, Bucket: str, Prefix: str) -> dict[str, Any]:
        del Bucket
        return {
            "Contents": [{"Key": key} for key in sorted(self.objects) if key.startswith(Prefix)]
        }

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        del Bucket
        self.objects.pop(Key, None)


class _FakeSsm:
    def __init__(self, params: dict[str, str]) -> None:
        self._params = params

    def get_parameter(self, *, Name: str) -> dict[str, Any]:
        return {"Parameter": {"Value": self._params[Name]}}


class _FakeCloudFront:
    def __init__(self) -> None:
        self.invalidations: list[tuple[str, list[str]]] = []

    def create_invalidation(
        self, *, DistributionId: str, InvalidationBatch: dict[str, Any]
    ) -> None:
        self.invalidations.append((DistributionId, InvalidationBatch["Paths"]["Items"]))


def _fake_preview(url: str, timeout: int) -> LinkPreviewData:
    del timeout
    clean = canonicalize_url(url)
    yt_id = extract_youtube_id(clean)
    if yt_id:
        return LinkPreviewData(
            url=clean,
            title="AI Video Walkthrough",
            summary="YouTube · AI Channel",
            domain="youtube.com",
            kind="video",
            thumbnail_url=f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg",
            thumbnail_bytes=b"\xff\xd8\xff\xe0yt-thumb",
            thumbnail_ext="jpg",
            thumbnail_content_type="image/jpeg",
        )
    return LinkPreviewData(
        url=clean,
        title="Engineering Article",
        summary="Architecture summary",
        domain="example.org",
        kind="article",
        thumbnail_url="https://example.org/thumb.png",
        thumbnail_bytes=b"\x89PNG\r\n\x1a\npng-thumb",
        thumbnail_ext="png",
        thumbnail_content_type="image/png",
    )


def _patch_local_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    real_load = AppSettings.load

    def _patched_load(
        environment: str | None = None, config_dir: Path | None = None
    ) -> AppSettings:
        loaded = real_load(environment=environment, config_dir=config_dir)
        return loaded.model_copy(update={"local_data_dir": str(tmp_path / ".local-data")})

    monkeypatch.setattr(
        notes_io.AppSettings,
        "load",
        classmethod(lambda cls, *a, **kw: _patched_load(*a, **kw)),
    )


def test_export_and_import_roundtrip_merge_and_replace(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _patch_local_settings(monkeypatch, tmp_path)

    # Import minimal JSON into local storage
    minimal_file = tmp_path / "minimal.json"
    minimal_file.write_text(
        json.dumps(
            [
                {
                    "url": "https://youtu.be/CbH_hTv5xfc?si=tracking123",
                    "note": "AI engineering notes",
                    "tags": ["AI", "Video"],
                },
                {
                    "url": "https://example.org/post?utm_source=test",
                    "title": "Custom Title",
                    "summary": "Custom Summary",
                    "note": "Useful guide",
                    "tags": ["Cloud"],
                    "created_at": "2026-01-01T00:00:00+00:00",
                },
            ]
        ),
        encoding="utf-8",
    )
    added, skipped = notes_io.import_notes(
        target="local",
        input_file=minimal_file,
        mode="merge",
        preview_fetcher=_fake_preview,
    )
    assert (added, skipped) == (2, 0)

    # Export and re-import with merge -> 0 duplicates added
    exported_file = tmp_path / "backup.json"
    records = notes_io.export_notes(target="local", output_file=exported_file)
    assert len(records) == 2
    assert records[0]["url"] == "https://youtu.be/CbH_hTv5xfc"

    added2, skipped2 = notes_io.import_notes(
        target="local",
        input_file=exported_file,
        mode="merge",
        preview_fetcher=_fake_preview,
    )
    assert (added2, skipped2) == (0, 2)

    # Replace mode with 1 entry removes the previous 2 notes and old thumbnails
    single_file = tmp_path / "single.json"
    single_file.write_text(
        json.dumps([{"url": "https://example.org/only", "note": "Fresh"}]),
        encoding="utf-8",
    )
    added3, skipped3 = notes_io.import_notes(
        target="local",
        input_file=single_file,
        mode="replace",
        preview_fetcher=_fake_preview,
    )
    assert (added3, skipped3) == (1, 0)
    local_storage = LocalNotesStorage(tmp_path / ".local-data" / "content")
    items = local_storage.load_items()
    assert len(items) == 1
    assert items[0].url == "https://example.org/only"


def test_sync_to_prod_and_from_prod_with_ssm_and_single_invalidation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _patch_local_settings(monkeypatch, tmp_path)

    s3 = _FakeS3()
    ssm = _FakeSsm(
        {
            "/prod/us-east-1/portfolio/storage/content_bucket_name": (
                "acct-us-east-1-prod-portfolio-content"
            ),
            "/prod/us-east-1/portfolio/cdn/distribution_id": "E123PROD",
        }
    )
    cf = _FakeCloudFront()

    # Seed local storage with 2 notes + thumbnails
    seed_file = tmp_path / "seed.json"
    seed_file.write_text(
        json.dumps(
            [
                {"url": "https://youtu.be/CbH_hTv5xfc", "note": "AI video", "tags": ["AI"]},
                {"url": "https://example.org/arch", "note": "Arch doc", "tags": ["Cloud"]},
            ]
        ),
        encoding="utf-8",
    )
    notes_io.import_notes(
        target="local",
        input_file=seed_file,
        mode="replace",
        preview_fetcher=_fake_preview,
    )

    # Sync local -> prod (reuses cached local thumbnails + single CloudFront invalidation)
    def _unexpected_network_fetch(url: str, timeout: int) -> LinkPreviewData:
        raise AssertionError(f"Should not scrape {url} when local thumbnail is cached ({timeout})")

    added, skipped = notes_io.sync_to_prod(
        mode="merge",
        ssm_client=ssm,
        s3_client=s3,
        cf_client=cf,
        preview_fetcher=_unexpected_network_fetch,
    )
    assert (added, skipped) == (2, 0)
    assert cf.invalidations == [("E123PROD", ["/feed/*"])]
    assert "feed/manifest.json" in s3.objects

    # Clear local storage, then sync prod -> local and verify thumbnails + items restored
    local_storage = LocalNotesStorage(tmp_path / ".local-data" / "content")
    for item in local_storage.load_items():
        local_storage.delete_thumbnail(item.thumbnail_path)
    local_storage.publish_feed([], page_size=6)
    assert local_storage.load_items() == []

    dl_added, dl_skipped = notes_io.sync_from_prod(
        mode="merge",
        ssm_client=ssm,
        s3_client=s3,
    )
    assert (dl_added, dl_skipped) == (2, 0)
    restored = local_storage.load_items()
    assert len(restored) == 2
    for item in restored:
        assert item.thumbnail_path is not None
        thumb_name = item.thumbnail_path.removeprefix("/thumbs/")
        assert local_storage.read_thumbnail(thumb_name) is not None
