"""Unified portable Portfolio Config CLI: export, import, sync (local <-> prod), & dev seed."""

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

# Ensure backend/ is importable when invoked as `python scripts/config_io.py` or under pytest.
_BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from portfolio_api.config.settings import AppSettings  # noqa: E402
from portfolio_api.data.notes_models import FieldNote  # noqa: E402
from portfolio_api.data.notes_storage import (  # noqa: E402
    LocalNotesStorage,
    NotesStorage,
    S3NotesStorage,
)
from portfolio_api.data.site_config_models import (  # noqa: E402
    PortfolioConfigImportRequest,
)
from portfolio_api.logic.card_ordering import enforce_pin_groups  # noqa: E402
from portfolio_api.logic.config_service import ConfigService  # noqa: E402
from portfolio_api.logic.craft_service import CraftService  # noqa: E402
from portfolio_api.logic.link_preview import (  # noqa: E402
    LinkPreviewData,
    canonicalize_url,
    fetch_link_preview,
)
from portfolio_api.logic.notes_service import NotesService, PreviewFetcher  # noqa: E402
from portfolio_api.logic.profile_service import ProfileService  # noqa: E402
from portfolio_api.logic.repos_service import ReposService  # noqa: E402
from scripts.seed_dev_notes import SAMPLE_NOTES  # noqa: E402

TargetEnv = Literal["local", "prod"]
ImportMode = Literal["merge", "replace"]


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
) -> tuple[AppSettings, NotesStorage, str]:
    if target == "local":
        settings = AppSettings.load("dev")
        return settings, LocalNotesStorage(root_dir=settings.resolved_local_content_dir()), ""

    settings = AppSettings.load(env_name)
    resolved_bucket = bucket_name.strip() or settings.aws.content_bucket_name.strip()
    if not resolved_bucket:
        ssm_path = f"/{env_name}/{settings.aws.region}/portfolio/storage/content_bucket_name"
        resolved_bucket = resolve_ssm_parameter(
            ssm_path, region=settings.aws.region, ssm_client=ssm_client
        )

    # Suppress per-operation invalidations; caller invalidates /feed/* once at the end.
    storage = S3NotesStorage(
        bucket_name=resolved_bucket,
        region=settings.aws.region,
        cloudfront_distribution_id="",
        cloudfront_distribution_id_ssm_param="",
        s3_client=s3_client,
    )
    return settings, storage, resolved_bucket


def _build_config_service(
    settings: AppSettings,
    storage: NotesStorage,
    preview_fetcher: PreviewFetcher | None = None,
) -> ConfigService:
    notes_service = NotesService(
        settings=settings,
        storage=storage,
        preview_fetcher=preview_fetcher,
    )
    repos_service = ReposService(settings=settings, storage=storage)
    craft_service = CraftService(settings=settings, storage=storage)
    profile_service = ProfileService(settings=settings, storage=storage)
    return ConfigService(
        settings=settings,
        storage=storage,
        notes_service=notes_service,
        repos_service=repos_service,
        craft_service=craft_service,
        profile_service=profile_service,
    )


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
            "CallerReference": f"config-io-{int(time.time() * 1000)}",
        },
    )
    return resolved_id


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


def export_config(
    *,
    target: TargetEnv,
    output_file: Path,
    env_name: str = "prod",
    bucket_name: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
) -> dict[str, Any]:
    """Export aggregated portfolio config from local dev or prod S3 to JSON."""
    settings, storage, _ = _build_storage(
        target=target,
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    bundle = _build_config_service(settings, storage).export_config()
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    print(
        f"Exported config from {target} -> {output_file} "
        f"({len(bundle['repos'])} repos, {len(bundle['notes'])} notes, "
        f"{len(bundle['craft'])} craft)"
    )
    return bundle


def import_config(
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
) -> dict[str, Any]:
    """Import aggregated portfolio config JSON into local dev or prod S3."""
    if not input_file.is_file():
        raise FileNotFoundError(f"Config file not found: {input_file}")

    raw_data = json.loads(input_file.read_text(encoding="utf-8"))
    if not isinstance(raw_data, dict):
        raise ValueError("Import JSON must be an aggregated portfolio-config object.")

    payload = PortfolioConfigImportRequest.model_validate({**raw_data, "mode": mode})
    settings, storage, _ = _build_storage(
        target=target,
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    result = _build_config_service(
        settings,
        storage,
        preview_fetcher=preview_fetcher,
    ).import_config(payload)

    if target == "prod":
        dist = _invalidate_feed_once(
            env_name=env_name,
            region=settings.aws.region,
            distribution_id=distribution_id,
            ssm_client=ssm_client,
            cf_client=cf_client,
        )
        if dist:
            print(f"Invalidated /feed/* on CloudFront distribution {dist}")

    print(
        f"Imported config into {target} (mode={mode}): "
        f"profile={result['profile_updated']}, craft={result['craft_updated']}, "
        f"repos=+{result['repos_added']}/{result['repos_skipped']}skip, "
        f"notes=+{result['notes_added']}/{result['notes_skipped']}skip"
    )
    return result


def seed_notes(
    *,
    mode: ImportMode = "merge",
    preview_fetcher: PreviewFetcher | None = None,
) -> tuple[int, int]:
    """Dev-only: seed built-in SAMPLE_NOTES into local .local-data/content/."""
    settings, storage, _ = _build_storage(target="local", env_name="dev")
    notes_service = NotesService(
        settings=settings,
        storage=storage,
        preview_fetcher=preview_fetcher,
    )
    if mode == "replace":
        for item in storage.load_items():
            storage.delete_thumbnail(item.thumbnail_path)
        storage.publish_feed([], settings.notes.page_size)
        existing_urls: set[str] = set()
    else:
        existing_urls = {canonicalize_url(item.url) for item in storage.load_items()}

    base_time = datetime.now(UTC)
    added = 0
    skipped = 0
    for idx, req in enumerate(reversed(SAMPLE_NOTES)):
        canonical = canonicalize_url(req.url)
        if canonical in existing_urls:
            skipped += 1
            continue
        ts = (base_time - timedelta(days=len(SAMPLE_NOTES) - 1 - idx)).isoformat()
        note, _ = notes_service.create_note(req, created_at=ts)
        existing_urls.add(canonical)
        added += 1
        print(f"Seeded [{note.kind}] {note.title}")

    print(f"Seeded local dev (mode={mode}): {added} added, {skipped} skipped.")
    return added, skipped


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
) -> dict[str, Any]:
    """Push local aggregated config & cached thumbnails up to prod S3."""
    dev_settings, local_storage, _ = _build_storage(target="local", env_name="dev")
    assert isinstance(local_storage, LocalNotesStorage)
    local_bundle = _build_config_service(dev_settings, local_storage).export_config()
    local_items = local_storage.load_items()
    local_by_url = {canonicalize_url(item.url): item for item in local_items}

    prod_settings, prod_storage, _ = _build_storage(
        target="prod",
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    payload = PortfolioConfigImportRequest.model_validate(
        {
            "mode": mode,
            "profile": local_bundle["profile"],
            "craft": local_bundle["craft"],
            "repos": local_bundle["repos"],
            "notes": local_bundle["notes"],
        }
    )
    fetcher = _local_thumb_preview_fetcher(
        local_by_url, local_storage, fallback_fetcher=preview_fetcher
    )
    result = _build_config_service(
        prod_settings,
        prod_storage,
        preview_fetcher=fetcher,
    ).import_config(payload)

    dist = _invalidate_feed_once(
        env_name=env_name,
        region=prod_settings.aws.region,
        distribution_id=distribution_id,
        ssm_client=ssm_client,
        cf_client=cf_client,
    )
    if dist:
        print(f"Invalidated /feed/* on CloudFront distribution {dist}")

    print(
        f"Synced local -> prod (mode={mode}): "
        f"profile={result['profile_updated']}, craft={result['craft_updated']}, "
        f"repos=+{result['repos_added']}/{result['repos_skipped']}skip, "
        f"notes=+{result['notes_added']}/{result['notes_skipped']}skip"
    )
    return result


def sync_from_prod(
    *,
    mode: ImportMode = "merge",
    env_name: str = "prod",
    bucket_name: str = "",
    ssm_client: Any | None = None,
    s3_client: Any | None = None,
) -> dict[str, Any]:
    """Pull prod S3 aggregated config & cached thumbnails down to local dev."""
    prod_settings, prod_storage, resolved_bucket = _build_storage(
        target="prod",
        env_name=env_name,
        bucket_name=bucket_name,
        ssm_client=ssm_client,
        s3_client=s3_client,
    )
    prod_cfg = prod_storage.load_site_config()
    prod_items = prod_storage.load_items()

    dev_settings, local_storage, _ = _build_storage(target="local", env_name="dev")
    assert isinstance(local_storage, LocalNotesStorage)

    local_cfg = local_storage.load_site_config()
    next_cfg = local_cfg.model_copy(
        update={
            "profile": prod_cfg.profile if prod_cfg.profile is not None else local_cfg.profile,
            "craft": prod_cfg.craft if prod_cfg.craft is not None else local_cfg.craft,
            "repos": prod_cfg.repos if prod_cfg.repos is not None else local_cfg.repos,
        }
    )

    if mode == "replace":
        for old in local_storage.load_items():
            local_storage.delete_thumbnail(old.thumbnail_path)
        local_items: list[FieldNote] = []
    else:
        local_items = local_storage.load_items()

    local_by_url = {canonicalize_url(item.url): item for item in local_items}
    s3 = s3_client or boto3.client("s3", region_name=prod_settings.aws.region)

    notes_added = 0
    notes_skipped = 0
    for item in prod_items:
        canonical = canonicalize_url(item.url)
        if canonical in local_by_url:
            notes_skipped += 1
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
        notes_added += 1

    ordered_local = enforce_pin_groups(local_items)
    manifest = local_storage.publish_all(
        items=ordered_local,
        site_config=next_cfg,
        page_size=dev_settings.notes.page_size,
    )
    print(
        f"Synced prod -> local (mode={mode}): "
        f"notes=+{notes_added}/{notes_skipped}skip, "
        f"profile={prod_cfg.profile is not None}, craft={prod_cfg.craft is not None}, "
        f"repos={len(next_cfg.repos) if next_cfg.repos is not None else 0}"
    )
    return {
        "notes_added": notes_added,
        "notes_skipped": notes_skipped,
        "manifest": manifest.model_dump(),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Unified portable Portfolio Config export, import, sync, and dev seed CLI."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_export = sub.add_parser("export", help="Export aggregated portfolio-config.json.")
    p_export.add_argument("--target", choices=("local", "prod"), default="prod")
    p_export.add_argument("--env", default="prod")
    p_export.add_argument("--file", default=".local-data/backups/portfolio-config.json")
    p_export.add_argument("--bucket", default="")

    p_import = sub.add_parser("import", help="Import aggregated portfolio-config.json.")
    p_import.add_argument("--target", choices=("local", "prod"), default="prod")
    p_import.add_argument("--env", default="prod")
    p_import.add_argument("--file", required=True)
    p_import.add_argument("--mode", choices=("merge", "replace"), default="merge")
    p_import.add_argument("--bucket", default="")
    p_import.add_argument("--distribution-id", default="")

    p_seed = sub.add_parser("seed", help="Dev-only: seed SAMPLE_NOTES into local storage.")
    p_seed.add_argument("--mode", choices=("merge", "replace"), default="merge")

    p_sync = sub.add_parser("sync", help="Sync aggregated config between local dev and prod S3.")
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
        export_config(
            target=args.target,
            output_file=_resolve_file(args.file),
            env_name=args.env,
            bucket_name=args.bucket,
        )
        return 0

    if args.command == "import":
        import_config(
            target=args.target,
            input_file=_resolve_file(args.file),
            mode=args.mode,
            env_name=args.env,
            bucket_name=args.bucket,
            distribution_id=args.distribution_id,
        )
        return 0

    if args.command == "seed":
        seed_notes(mode=args.mode)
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
