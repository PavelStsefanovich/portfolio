"""Portable Field Notes CLI: export, import, seed, and sync between local dev & AWS S3."""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import time
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import boto3

# Ensure backend/ is importable when invoked as `python scripts/notes_io.py` or under pytest.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from portfolio_api.config.settings import AppSettings  # noqa: E402
from portfolio_api.data.notes_models import (  # noqa: E402
    FieldNote,
    FieldNoteCreateRequest,
    FieldNotesManifest,
)
from portfolio_api.data.notes_storage import (  # noqa: E402
    LocalNotesStorage,
    NotesStorage,
    S3NotesStorage,
)
from portfolio_api.logic.link_preview import (  # noqa: E402
    LinkPreviewData,
    canonicalize_url,
    fetch_link_preview,
)
from portfolio_api.logic.notes_service import NotesService, PreviewFetcher  # noqa: E402
from scripts.seed_dev_notes import SAMPLE_NOTES  # noqa: E402

TargetEnv = Literal["local", "prod"]
ImportMode = Literal["merge", "replace"]
SyncDirection = Literal["to-prod", "from-prod"]


def resolve_ssm_parameter(
    name: str,
    *,
    region: str = "us-east-1",
    ssm_client: Any | None = None,
) -> str:
    """Resolve an AWS SSM parameter value as a stripped string."""
    client = ssm_client or boto3.client("ssm", region_name=region)
    resp = client.get_parameter(Name=name)
    value = str(resp.get("Parameter", {}).get("Value", "")).strip()
    if not value:
        raise RuntimeError(f"SSM parameter '{name}' returned an empty value.")
    return value


def _build_storage(
    *,
    target: TargetEnv,
    env_name: str,
    bucket_name: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
) -> tuple[AppSettings, NotesStorage]:
    if target == "local":
        settings = AppSettings.load("dev")
        return settings, LocalNotesStorage(root_dir=settings.resolved_local_content_dir())

    settings = AppSettings.load(env_name)
    resolved_bucket = bucket_name.strip() or settings.aws.content_bucket_name.strip()
    if not resolved_bucket:
        ssm_path = f"/{env_name}/{settings.aws.region}/portfolio/storage/content_bucket_name"
        resolved_bucket = resolve_ssm_parameter(
            ssm_path, region=settings.aws.region, ssm_client=ssm_client
        )

    # Suppress per-note CloudFront invalidations during batch operations; caller invalidates once.
    storage = S3NotesStorage(
        bucket_name=resolved_bucket,
        region=settings.aws.region,
        cloudfront_distribution_id="",
        cloudfront_distribution_id_ssm_param="",
        s3_client=s3_client,
    )
    return settings, storage


def _invalidate_feed_once(
    *,
    env_name: str,
    region: str,
    distribution_id: str = "",
    ssm_client: Any | None = None,
    cf_client: Any | None = None,
) -> str | None:
    resolved_id = distribution_id.strip()
    if not resolved_id:
        ssm_path = f"/{env_name}/{region}/portfolio/cdn/distribution_id"
        try:
            resolved_id = resolve_ssm_parameter(ssm_path, region=region, ssm_client=ssm_client)
        except Exception as exc:
            print(f"Warning: skipping CloudFront invalidation ({exc})", file=sys.stderr)
            return None

    client = cf_client or boto3.client("cloudfront", region_name=region)
    client.create_invalidation(
        DistributionId=resolved_id,
        InvalidationBatch={
            "Paths": {"Quantity": 1, "Items": ["/feed/*"]},
            "CallerReference": f"notes-io-{int(time.time() * 1000)}",
        },
    )
    return resolved_id


def _note_to_portable_record(note: FieldNote) -> dict[str, Any]:
    return {
        "url": note.url,
        "title": note.title,
        "summary": note.summary,
        "note": note.note,
        "tags": list(note.tags),
        "kind": note.kind,
        "created_at": note.created_at,
        "updated_at": note.updated_at,
    }


def _clear_existing_notes(storage: NotesStorage, page_size: int) -> None:
    existing = storage.load_items()
    for item in existing:
        storage.delete_thumbnail(item.thumbnail_path)
    storage.publish_feed([], page_size)


def _apply_note_entries(
    *,
    entries: Sequence[tuple[FieldNoteCreateRequest, str | None]],
    storage: NotesStorage,
    settings: AppSettings,
    mode: ImportMode,
    preview_fetcher: PreviewFetcher | None = None,
) -> tuple[int, int, FieldNotesManifest | None]:
    if mode == "replace":
        _clear_existing_notes(storage, settings.notes.page_size)
        existing_urls: set[str] = set()
    else:
        existing_urls = {canonicalize_url(item.url) for item in storage.load_items()}

    service = NotesService(
        settings=settings,
        storage=storage,
        preview_fetcher=preview_fetcher,
    )
    base_time = datetime.now(UTC)
    added = 0
    skipped = 0
    last_manifest: FieldNotesManifest | None = None

    for idx, (req, explicit_created_at) in enumerate(entries):
        canonical = canonicalize_url(req.url)
        if canonical in existing_urls:
            skipped += 1
            print(f"Skipping existing: {canonical}")
            continue
        ts = explicit_created_at or (base_time - timedelta(seconds=idx)).isoformat()
        note, last_manifest = service.create_note(req, created_at=ts)
        existing_urls.add(canonical)
        added += 1
        print(f"Imported [{note.kind}] {note.title} ({note.url}) -> thumb={note.thumbnail_path}")

    return added, skipped, last_manifest


def export_notes(
    *,
    target: TargetEnv,
    output_file: Path,
    env_name: str = "prod",
    bucket_name: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
) -> list[dict[str, Any]]:
    """Export Field Notes from local dev or prod S3 into a portable JSON file."""
    _, storage = _build_storage(
        target=target,
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    records = [_note_to_portable_record(item) for item in storage.load_items()]
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {len(records)} Field Note(s) from {target} -> {output_file}")
    return records


def import_notes(
    *,
    target: TargetEnv,
    input_file: Path,
    mode: ImportMode = "merge",
    env_name: str = "prod",
    bucket_name: str = "",
    distribution_id: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
    cf_client: Any | None = None,
    preview_fetcher: PreviewFetcher | None = None,
) -> tuple[int, int]:
    """Import Field Notes from a portable JSON file into local dev or prod S3."""
    if not input_file.is_file():
        raise FileNotFoundError(f"Import file not found: {input_file}")

    raw_data = json.loads(input_file.read_text(encoding="utf-8"))
    if not isinstance(raw_data, list):
        raise ValueError("Import JSON must be an array of Field Note objects.")

    entries: list[tuple[FieldNoteCreateRequest, str | None]] = []
    for raw_item in raw_data:
        if not isinstance(raw_item, dict):
            raise ValueError("Each item in import JSON must be an object.")
        req = FieldNoteCreateRequest.model_validate(raw_item)
        created_at = raw_item.get("created_at")
        entries.append((req, str(created_at) if created_at else None))

    settings, storage = _build_storage(
        target=target,
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    added, skipped, _ = _apply_note_entries(
        entries=entries,
        storage=storage,
        settings=settings,
        mode=mode,
        preview_fetcher=preview_fetcher,
    )

    if target == "prod" and (added > 0 or mode == "replace"):
        dist = _invalidate_feed_once(
            env_name=env_name,
            region=settings.aws.region,
            distribution_id=distribution_id,
            ssm_client=ssm_client,
            cf_client=cf_client,
        )
        if dist:
            print(f"Invalidated /feed/* on CloudFront distribution {dist}")

    print(f"Done ({target}, mode={mode}): {added} imported, {skipped} skipped.")
    return added, skipped


def seed_notes(
    *,
    target: TargetEnv,
    mode: ImportMode = "merge",
    env_name: str = "prod",
    bucket_name: str = "",
    distribution_id: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
    cf_client: Any | None = None,
    preview_fetcher: PreviewFetcher | None = None,
) -> tuple[int, int]:
    """Seed built-in SAMPLE_NOTES (YouTube AI video + 7 engineering links) into local or prod."""
    settings, storage = _build_storage(
        target=target,
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    base_time = datetime.now(UTC)
    entries = [
        (req, (base_time - timedelta(days=idx)).isoformat())
        for idx, req in enumerate(SAMPLE_NOTES)
    ]
    added, skipped, _ = _apply_note_entries(
        entries=entries,
        storage=storage,
        settings=settings,
        mode=mode,
        preview_fetcher=preview_fetcher,
    )

    if target == "prod" and (added > 0 or mode == "replace"):
        dist = _invalidate_feed_once(
            env_name=env_name,
            region=settings.aws.region,
            distribution_id=distribution_id,
            ssm_client=ssm_client,
            cf_client=cf_client,
        )
        if dist:
            print(f"Invalidated /feed/* on CloudFront distribution {dist}")

    print(f"Seeded {target} (mode={mode}): {added} added, {skipped} skipped.")
    return added, skipped


def _local_thumb_preview_fetcher(
    local_items_by_url: dict[str, FieldNote],
    local_storage: LocalNotesStorage,
    fallback_fetcher: PreviewFetcher | None = None,
) -> PreviewFetcher:
    """Reuse cached local thumbnail bytes when syncing local -> prod without re-scraping."""
    fallback = fallback_fetcher or (lambda url, timeout: fetch_link_preview(url, timeout=timeout))

    def _fetch(url: str, timeout: int) -> LinkPreviewData:
        canonical = canonicalize_url(url)
        existing = local_items_by_url.get(canonical)
        if existing and existing.thumbnail_path and existing.thumbnail_path.startswith("/thumbs/"):
            filename = existing.thumbnail_path.removeprefix("/thumbs/")
            thumb_path = local_storage.read_thumbnail(filename)
            if thumb_path is not None:
                ext = thumb_path.suffix.lstrip(".").lower() or "jpg"
                ctype, _ = mimetypes.guess_type(thumb_path.name)
                return LinkPreviewData(
                    url=canonical,
                    title=existing.title,
                    summary=existing.summary,
                    domain=existing.domain,
                    kind=existing.kind,
                    thumbnail_url=None,
                    thumbnail_bytes=thumb_path.read_bytes(),
                    thumbnail_ext=ext,
                    thumbnail_content_type=ctype or "image/jpeg",
                )
        return fallback(url, timeout)

    return _fetch


def sync_to_prod(
    *,
    mode: ImportMode = "merge",
    env_name: str = "prod",
    bucket_name: str = "",
    distribution_id: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
    cf_client: Any | None = None,
    preview_fetcher: PreviewFetcher | None = None,
) -> tuple[int, int]:
    """Sync local .local-data/content/ Field Notes up to production S3."""
    dev_settings, local_storage = _build_storage(target="local", env_name="dev")
    del dev_settings
    local_items = local_storage.load_items()
    if not local_items:
        print("No local Field Notes found in .local-data/content/. Nothing to sync.")
        return 0, 0

    prod_settings, prod_storage = _build_storage(
        target="prod",
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    local_by_url = {canonicalize_url(item.url): item for item in local_items}
    entries = [
        (
            FieldNoteCreateRequest(
                url=item.url,
                title=item.title,
                summary=item.summary,
                note=item.note,
                tags=item.tags,
            ),
            item.created_at,
        )
        for item in local_items
    ]
    fetcher = _local_thumb_preview_fetcher(
        local_by_url, local_storage, fallback_fetcher=preview_fetcher
    )
    added, skipped, _ = _apply_note_entries(
        entries=entries,
        storage=prod_storage,
        settings=prod_settings,
        mode=mode,
        preview_fetcher=fetcher,
    )

    if added > 0 or mode == "replace":
        dist = _invalidate_feed_once(
            env_name=env_name,
            region=prod_settings.aws.region,
            distribution_id=distribution_id,
            ssm_client=ssm_client,
            cf_client=cf_client,
        )
        if dist:
            print(f"Invalidated /feed/* on CloudFront distribution {dist}")

    print(f"Synced local -> prod (mode={mode}): {added} uploaded, {skipped} skipped.")
    return added, skipped


def sync_from_prod(
    *,
    mode: ImportMode = "merge",
    env_name: str = "prod",
    bucket_name: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
) -> tuple[int, int]:
    """Pull production S3 Field Notes and cached thumbnails down to .local-data/content/."""
    prod_settings, prod_storage = _build_storage(
        target="prod",
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    prod_items = prod_storage.load_items()

    dev_settings, local_storage = _build_storage(target="local", env_name="dev")
    assert isinstance(local_storage, LocalNotesStorage)

    if mode == "replace":
        _clear_existing_notes(local_storage, dev_settings.notes.page_size)
        local_items: list[FieldNote] = []
    else:
        local_items = local_storage.load_items()

    local_by_url = {canonicalize_url(item.url): item for item in local_items}
    resolved_bucket = bucket_name.strip() or prod_settings.aws.content_bucket_name.strip()
    if not resolved_bucket:
        ssm_path = f"/{env_name}/{prod_settings.aws.region}/portfolio/storage/content_bucket_name"
        resolved_bucket = resolve_ssm_parameter(
            ssm_path, region=prod_settings.aws.region, ssm_client=ssm_client
        )
    s3 = s3_client or boto3.client("s3", region_name=prod_settings.aws.region)

    added = 0
    skipped = 0
    for item in prod_items:
        canonical = canonicalize_url(item.url)
        if canonical in local_by_url:
            skipped += 1
            continue

        new_thumb_path = item.thumbnail_path
        if item.thumbnail_path and item.thumbnail_path.startswith("/thumbs/"):
            filename = item.thumbnail_path.removeprefix("/thumbs/")
            key = f"thumbs/{filename}"
            try:
                obj = s3.get_object(Bucket=resolved_bucket, Key=key)
                thumb_bytes = obj["Body"].read()
                ext = filename.rsplit(".", 1)[-1] if "." in filename else "jpg"
                ctype = str(obj.get("ContentType") or "image/jpeg")
                new_thumb_path = local_storage.save_thumbnail(
                    note_id=item.id,
                    ext=ext,
                    data=thumb_bytes,
                    content_type=ctype,
                )
            except Exception as exc:
                print(f"Warning: could not download {key}: {exc}", file=sys.stderr)
                new_thumb_path = None

        copied = item.model_copy(update={"thumbnail_path": new_thumb_path})
        local_items.append(copied)
        local_by_url[canonical] = copied
        added += 1

    local_items.sort(key=lambda item: item.created_at, reverse=True)
    local_storage.publish_feed(local_items, dev_settings.notes.page_size)
    print(f"Synced prod -> local (mode={mode}): {added} downloaded, {skipped} skipped.")
    return added, skipped


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Portable Field Notes export, import, seed, and sync CLI."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_export = sub.add_parser("export", help="Export Field Notes to a portable JSON file.")
    p_export.add_argument("--target", choices=("local", "prod"), default="prod")
    p_export.add_argument("--env", default="prod")
    p_export.add_argument("--file", default=".local-data/backups/field-notes.json")
    p_export.add_argument("--bucket", default="")

    p_import = sub.add_parser("import", help="Import Field Notes from a portable JSON file.")
    p_import.add_argument("--target", choices=("local", "prod"), default="prod")
    p_import.add_argument("--env", default="prod")
    p_import.add_argument("--file", required=True)
    p_import.add_argument("--mode", choices=("merge", "replace"), default="merge")
    p_import.add_argument("--bucket", default="")
    p_import.add_argument("--distribution-id", default="")

    p_seed = sub.add_parser("seed", help="Seed built-in SAMPLE_NOTES into local or prod.")
    p_seed.add_argument("--target", choices=("local", "prod"), default="local")
    p_seed.add_argument("--env", default="prod")
    p_seed.add_argument("--mode", choices=("merge", "replace"), default="merge")
    p_seed.add_argument("--bucket", default="")
    p_seed.add_argument("--distribution-id", default="")

    p_sync = sub.add_parser("sync", help="Sync Field Notes between local dev and prod S3.")
    p_sync.add_argument("--direction", choices=("to-prod", "from-prod"), required=True)
    p_sync.add_argument("--env", default="prod")
    p_sync.add_argument("--mode", choices=("merge", "replace"), default="merge")
    p_sync.add_argument("--bucket", default="")
    p_sync.add_argument("--distribution-id", default="")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    workspace_root = _BACKEND_DIR.parent

    def _resolve_file(raw_path: str) -> Path:
        p = Path(raw_path)
        return p if p.is_absolute() else (workspace_root / p)

    if args.command == "export":
        export_notes(
            target=args.target,
            output_file=_resolve_file(args.file),
            env_name=args.env,
            bucket_name=args.bucket,
        )
        return 0

    if args.command == "import":
        import_notes(
            target=args.target,
            input_file=_resolve_file(args.file),
            mode=args.mode,
            env_name=args.env,
            bucket_name=args.bucket,
            distribution_id=args.distribution_id,
        )
        return 0

    if args.command == "seed":
        seed_notes(
            target=args.target,
            mode=args.mode,
            env_name=args.env,
            bucket_name=args.bucket,
            distribution_id=args.distribution_id,
        )
        return 0

    if args.command == "sync":
        if args.direction == "to-prod":
            sync_to_prod(
                mode=args.mode,
                env_name=args.env,
                bucket_name=args.bucket,
                distribution_id=args.distribution_id,
            )
        else:
            sync_from_prod(
                mode=args.mode,
                env_name=args.env,
                bucket_name=args.bucket,
            )
        return 0

    parser.error(f"Unsupported command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
