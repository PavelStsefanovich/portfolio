"""Storage adapters for Field Notes static feed chunks and cached thumbnails."""

from __future__ import annotations

import json
import logging
import math
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import boto3
from botocore.exceptions import ClientError

from portfolio_api.data.notes_models import (
    FieldNote,
    FieldNotesManifest,
    FieldNotesPage,
)

logger = logging.getLogger(__name__)


class NotesStorage(Protocol):
    """Port for reading/publishing Field Notes feed pages and thumbnail assets."""

    def load_items(self) -> list[FieldNote]:
        """Load canonical ordered list of all Field Notes."""
        ...

    def publish_feed(self, items: list[FieldNote], page_size: int) -> FieldNotesManifest:
        """Persist canonical items plus chunked public manifest/page-N JSON files."""
        ...

    def save_thumbnail(
        self, note_id: str, ext: str, data: bytes, content_type: str
    ) -> str:
        """Store thumbnail bytes and return public path (/thumbs/<file>)."""
        ...

    def delete_thumbnail(self, thumbnail_path: str | None) -> None:
        """Delete an existing thumbnail object if present."""
        ...


def _build_feed_artifacts(
    items: list[FieldNote],
    page_size: int,
) -> tuple[FieldNotesManifest, list[tuple[int, FieldNotesPage]]]:
    now_iso = datetime.now(UTC).isoformat()
    total = len(items)
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 0

    tags_seen: dict[str, str] = {}
    for item in items:
        for tag in item.tags:
            tags_seen.setdefault(tag.lower(), tag)
    sorted_tags = sorted(tags_seen.values(), key=str.lower)

    manifest = FieldNotesManifest(
        total=total,
        page_size=page_size,
        total_pages=total_pages,
        tags=sorted_tags,
        updated_at=now_iso,
    )

    pages: list[tuple[int, FieldNotesPage]] = []
    for page_num in range(1, total_pages + 1):
        start = (page_num - 1) * page_size
        chunk = items[start : start + page_size]
        pages.append(
            (
                page_num,
                FieldNotesPage(
                    page=page_num,
                    total_pages=total_pages,
                    total=total,
                    has_more=page_num < total_pages,
                    items=chunk,
                ),
            )
        )
    return manifest, pages


class LocalNotesStorage:
    """Filesystem storage under .local-data/content/ for local dev & unit tests."""

    def __init__(self, root_dir: Path) -> None:
        self._root = root_dir.resolve()
        self._feed_dir = self._root / "feed"
        self._thumbs_dir = self._root / "thumbs"

    def _safe_child(self, base: Path, filename: str) -> Path:
        candidate = (base / filename).resolve()
        if candidate.parent != base.resolve():
            raise ValueError("Invalid storage filename.")
        return candidate

    def load_items(self) -> list[FieldNote]:
        items_path = self._feed_dir / "items.json"
        if not items_path.is_file():
            return []
        raw = json.loads(items_path.read_text(encoding="utf-8"))
        return [FieldNote.model_validate(item) for item in raw]

    def publish_feed(self, items: list[FieldNote], page_size: int) -> FieldNotesManifest:
        self._feed_dir.mkdir(parents=True, exist_ok=True)
        manifest, pages = _build_feed_artifacts(items, page_size)

        (self._feed_dir / "items.json").write_text(
            json.dumps([item.model_dump() for item in items], indent=2),
            encoding="utf-8",
        )
        (self._feed_dir / "manifest.json").write_text(
            manifest.model_dump_json(indent=2),
            encoding="utf-8",
        )

        # Remove stale page-*.json before writing current chunks.
        for old_page in self._feed_dir.glob("page-*.json"):
            old_page.unlink()

        for page_num, page_obj in pages:
            (self._feed_dir / f"page-{page_num}.json").write_text(
                page_obj.model_dump_json(indent=2),
                encoding="utf-8",
            )
        return manifest

    def save_thumbnail(
        self, note_id: str, ext: str, data: bytes, content_type: str
    ) -> str:
        del content_type
        self._thumbs_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{note_id}.{ext.lstrip('.')}"
        target = self._safe_child(self._thumbs_dir, filename)
        target.write_bytes(data)
        return f"/thumbs/{filename}"

    def delete_thumbnail(self, thumbnail_path: str | None) -> None:
        if not thumbnail_path or not thumbnail_path.startswith("/thumbs/"):
            return
        filename = thumbnail_path.removeprefix("/thumbs/")
        target = self._safe_child(self._thumbs_dir, filename)
        if target.is_file():
            target.unlink()

    def read_public_feed_file(self, filename: str) -> bytes | None:
        """Read manifest.json or page-*.json for local dev serving (blocks items.json)."""
        if filename == "items.json" or not filename.endswith(".json"):
            return None
        target = self._safe_child(self._feed_dir, filename)
        return target.read_bytes() if target.is_file() else None

    def read_thumbnail(self, filename: str) -> Path | None:
        target = self._safe_child(self._thumbs_dir, filename)
        return target if target.is_file() else None


class S3NotesStorage:
    """S3-backed storage publishing edge-cached /feed/* and /thumbs/* objects."""

    def __init__(
        self,
        *,
        bucket_name: str,
        region: str,
        cloudfront_distribution_id: str = "",
        cloudfront_distribution_id_ssm_param: str = "",
        s3_client: Any | None = None,
        cf_client: Any | None = None,
        ssm_client: Any | None = None,
    ) -> None:
        if not bucket_name.strip():
            raise ValueError("PORTFOLIO_AWS__CONTENT_BUCKET_NAME must be configured for S3 notes.")
        self._bucket = bucket_name.strip()
        self._region = region
        self._distribution_id = cloudfront_distribution_id.strip()
        self._distribution_id_ssm_param = cloudfront_distribution_id_ssm_param.strip()
        self._s3 = s3_client or boto3.client("s3", region_name=region)
        self._cf = cf_client
        self._ssm = ssm_client
        self._ssm_lookup_attempted = False

    def _resolve_distribution_id(self) -> str:
        if self._distribution_id:
            return self._distribution_id
        if self._distribution_id_ssm_param and not self._ssm_lookup_attempted:
            self._ssm_lookup_attempted = True
            try:
                self._ssm = self._ssm or boto3.client("ssm", region_name=self._region)
                resp = self._ssm.get_parameter(Name=self._distribution_id_ssm_param)
                value = str(resp.get("Parameter", {}).get("Value", "")).strip()
                if value:
                    self._distribution_id = value
            except Exception:
                logger.warning(
                    "Failed to resolve CloudFront distribution ID from SSM parameter %s",
                    self._distribution_id_ssm_param,
                    exc_info=True,
                )
        return self._distribution_id

    def load_items(self) -> list[FieldNote]:
        try:
            resp = self._s3.get_object(Bucket=self._bucket, Key="feed/items.json")
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404"):
                return []
            raise
        raw = json.loads(resp["Body"].read().decode("utf-8"))
        return [FieldNote.model_validate(item) for item in raw]

    def publish_feed(self, items: list[FieldNote], page_size: int) -> FieldNotesManifest:
        manifest, pages = _build_feed_artifacts(items, page_size)

        self._s3.put_object(
            Bucket=self._bucket,
            Key="feed/items.json",
            Body=json.dumps([item.model_dump() for item in items]).encode("utf-8"),
            ContentType="application/json",
            CacheControl="no-store",
        )
        self._s3.put_object(
            Bucket=self._bucket,
            Key="feed/manifest.json",
            Body=manifest.model_dump_json().encode("utf-8"),
            ContentType="application/json",
            CacheControl="public, max-age=60, must-revalidate",
        )

        valid_keys = {f"feed/page-{page_num}.json" for page_num, _ in pages}
        for page_num, page_obj in pages:
            self._s3.put_object(
                Bucket=self._bucket,
                Key=f"feed/page-{page_num}.json",
                Body=page_obj.model_dump_json().encode("utf-8"),
                ContentType="application/json",
                CacheControl="public, max-age=60, must-revalidate",
            )

        listed = self._s3.list_objects_v2(Bucket=self._bucket, Prefix="feed/page-")
        for obj in listed.get("Contents", []):
            key = obj.get("Key", "")
            if key not in valid_keys:
                self._s3.delete_object(Bucket=self._bucket, Key=key)

        dist_id = self._resolve_distribution_id()
        if dist_id:
            try:
                self._cf = self._cf or boto3.client("cloudfront", region_name=self._region)
                self._cf.create_invalidation(
                    DistributionId=dist_id,
                    InvalidationBatch={
                        "Paths": {"Quantity": 1, "Items": ["/feed/*"]},
                        "CallerReference": f"notes-{int(time.time() * 1000)}",
                    },
                )
            except Exception:
                logger.warning("CloudFront invalidation failed for /feed/*", exc_info=True)

        return manifest

    def save_thumbnail(
        self, note_id: str, ext: str, data: bytes, content_type: str
    ) -> str:
        filename = f"{note_id}.{ext.lstrip('.')}"
        self._s3.put_object(
            Bucket=self._bucket,
            Key=f"thumbs/{filename}",
            Body=data,
            ContentType=content_type,
            CacheControl="public, max-age=31536000, immutable",
        )
        return f"/thumbs/{filename}"

    def delete_thumbnail(self, thumbnail_path: str | None) -> None:
        if not thumbnail_path or not thumbnail_path.startswith("/thumbs/"):
            return
        filename = thumbnail_path.removeprefix("/thumbs/")
        self._s3.delete_object(Bucket=self._bucket, Key=f"thumbs/{filename}")
