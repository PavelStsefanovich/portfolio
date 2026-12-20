"""Unit tests for unified aggregated portfolio config export, import, sync, and dev seed CLI."""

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
from scripts import config_io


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
        config_io.AppSettings,
        "load",
        classmethod(lambda cls, *a, **kw: _patched_load(*a, **kw)),
    )


def test_export_and_import_aggregated_config_roundtrip(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _patch_local_settings(monkeypatch, tmp_path)

    cfg_file = tmp_path / "portfolio-config.json"
    bundle = config_io.export_config(target="local", output_file=cfg_file)
    assert bundle["kind"] == "portfolio-config"
    assert len(bundle["craft"]) == 4
    assert len(bundle["repos"]) == 4

    bundle["profile"]["city"] = "Seattle, WA"
    bundle["notes"] = [
        {
            "url": "https://youtu.be/CbH_hTv5xfc?si=tracking123",
            "title": "AI Talk",
            "note": "Pinned note",
            "tags": ["AI"],
            "pinned": True,
        }
    ]
    cfg_file.write_text(json.dumps(bundle), encoding="utf-8")

    result = config_io.import_config(
        target="local",
        input_file=cfg_file,
        mode="replace",
        preview_fetcher=_fake_preview,
    )
    assert result["profile_updated"] is True
    assert result["notes_added"] == 1

    exported2 = config_io.export_config(target="local", output_file=tmp_path / "out2.json")
    assert exported2["profile"]["city"] == "Seattle, WA"
    assert exported2["notes"][0]["pinned"] is True


def test_sync_to_prod_and_from_prod_with_single_invalidation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _patch_local_settings(monkeypatch, tmp_path)
    ssm = _FakeSsm(
        {
            "/prod/us-east-1/portfolio/storage/content_bucket_name": "acct-prod-content",
            "/prod/us-east-1/portfolio/cdn/distribution_id": "E123PROD",
        }
    )
    s3 = _FakeS3()
    cf = _FakeCloudFront()

    # Dev-only seed notes
    added, skipped = config_io.seed_notes(mode="replace", preview_fetcher=_fake_preview)
    assert added > 0 and skipped == 0

    def _no_network_fetch(url: str, timeout: int) -> LinkPreviewData:
        raise AssertionError(f"Should reuse cached local thumbnail for {url} ({timeout})")

    to_prod = config_io.sync_to_prod(
        mode="replace",
        ssm_client=ssm,
        s3_client=s3,
        cf_client=cf,
        preview_fetcher=_no_network_fetch,
    )
    assert to_prod["notes_added"] == added
    assert cf.invalidations == [("E123PROD", ["/feed/*"])]
    assert "feed/site-config.json" in s3.objects
    assert "feed/manifest.json" in s3.objects

    # Wipe local storage and pull back from prod
    local_storage = LocalNotesStorage(tmp_path / ".local-data" / "content")
    for item in local_storage.load_items():
        local_storage.delete_thumbnail(item.thumbnail_path)
    local_storage.publish_feed([], page_size=6)

    from_prod = config_io.sync_from_prod(
        mode="replace",
        ssm_client=ssm,
        s3_client=s3,
    )
    assert from_prod["notes_added"] == added
    restored = local_storage.load_items()
    assert len(restored) == added
    assert all(item.thumbnail_path is not None for item in restored)
