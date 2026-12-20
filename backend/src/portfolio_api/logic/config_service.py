"""Domain service for exporting and importing the single aggregated portfolio config."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.notes_models import FieldNote, FieldNoteImportItem
from portfolio_api.data.notes_storage import NotesStorage
from portfolio_api.data.repos_models import FeaturedRepo, FeaturedRepoImportItem
from portfolio_api.data.site_config_models import (
    PortfolioConfigImportRequest,
    SiteConfigBundle,
)
from portfolio_api.logic.card_ordering import enforce_pin_groups, insert_new_card
from portfolio_api.logic.craft_service import CraftService
from portfolio_api.logic.link_preview import canonicalize_url
from portfolio_api.logic.notes_service import NotesService
from portfolio_api.logic.profile_service import ProfileService
from portfolio_api.logic.repos_service import ReposService


def _normalize_repo_url(url: str) -> str:
    return url.strip().rstrip("/").lower()


def _merge_or_replace_repos(
    *,
    existing: list[FeaturedRepo],
    incoming: list[FeaturedRepoImportItem],
    mode: Literal["merge", "replace"],
    base_time: datetime,
) -> tuple[list[FeaturedRepo], int, int]:
    added = 0
    skipped = 0

    if mode == "replace":
        new_items: list[FeaturedRepo] = []
        seen_urls: set[str] = set()
        seen_names: set[str] = set()
        used_ids: set[str] = set()
        for idx, entry in enumerate(incoming):
            url_key = _normalize_repo_url(entry.url)
            name_key = entry.name.lower()
            if url_key in seen_urls or name_key in seen_names:
                skipped += 1
                continue
            created_at = entry.created_at or (base_time - timedelta(seconds=idx)).isoformat()
            updated_at = entry.updated_at or created_at
            repo_id = (
                entry.id.strip()
                if entry.id and entry.id.strip() and entry.id.strip() not in used_ids
                else uuid.uuid4().hex[:12]
            )
            used_ids.add(repo_id)
            seen_urls.add(url_key)
            seen_names.add(name_key)
            new_items.append(
                FeaturedRepo(
                    id=repo_id,
                    name=entry.name,
                    language=entry.language,
                    description=entry.description,
                    url=entry.url,
                    icon=entry.icon,
                    highlights=entry.highlights,
                    pinned=entry.pinned,
                    created_at=created_at,
                    updated_at=updated_at,
                )
            )
            added += 1
        return enforce_pin_groups(new_items), added, skipped

    current = list(existing)
    seen_urls = {_normalize_repo_url(item.url) for item in current}
    seen_names = {item.name.lower() for item in current}
    used_ids = {item.id for item in current}
    to_insert: list[FeaturedRepo] = []
    for idx, entry in enumerate(incoming):
        url_key = _normalize_repo_url(entry.url)
        name_key = entry.name.lower()
        if url_key in seen_urls or name_key in seen_names:
            skipped += 1
            continue
        created_at = entry.created_at or (base_time - timedelta(seconds=idx)).isoformat()
        updated_at = entry.updated_at or created_at
        repo_id = (
            entry.id.strip()
            if entry.id and entry.id.strip() and entry.id.strip() not in used_ids
            else uuid.uuid4().hex[:12]
        )
        used_ids.add(repo_id)
        seen_urls.add(url_key)
        seen_names.add(name_key)
        to_insert.append(
            FeaturedRepo(
                id=repo_id,
                name=entry.name,
                language=entry.language,
                description=entry.description,
                url=entry.url,
                icon=entry.icon,
                highlights=entry.highlights,
                pinned=entry.pinned,
                created_at=created_at,
                updated_at=updated_at,
            )
        )
        added += 1

    for repo in reversed(to_insert):
        current = insert_new_card(current, repo)
    return current, added, skipped


class ConfigService:
    """Exports and imports profile, craft, repos, and notes as one portable JSON file."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        storage: NotesStorage,
        notes_service: NotesService,
        repos_service: ReposService,
        craft_service: CraftService,
        profile_service: ProfileService,
    ) -> None:
        self._settings = settings
        self._storage = storage
        self._notes = notes_service
        self._repos = repos_service
        self._craft = craft_service
        self._profile = profile_service

    def export_config(self) -> dict[str, Any]:
        """Return aggregated portfolio-config envelope with defaults filled in."""
        return {
            "version": 1,
            "kind": "portfolio-config",
            "exported_at": datetime.now(UTC).isoformat(),
            "profile": self._profile.get_profile().model_dump(),
            "craft": [item.model_dump() for item in self._craft.get_craft()],
            "repos": self._repos.export_repos(),
            "notes": self._notes.export_notes(),
        }

    def _apply_notes(
        self,
        *,
        existing_items: list[FieldNote],
        incoming: list[FieldNoteImportItem],
        mode: Literal["merge", "replace"],
        base_time: datetime,
    ) -> tuple[list[FieldNote], int, int]:
        existing_by_url = {canonicalize_url(item.url): item for item in existing_items}
        added = 0
        skipped = 0

        if mode == "replace":
            new_items: list[FieldNote] = []
            seen_urls: set[str] = set()
            kept_thumbs: set[str] = set()
            for idx, entry in enumerate(incoming):
                canonical = canonicalize_url(entry.url)
                if canonical in seen_urls:
                    skipped += 1
                    continue
                default_ts = (base_time - timedelta(seconds=idx)).isoformat()
                note, thumb = self._notes._build_imported_note(  # noqa: SLF001
                    entry,
                    existing_by_url=existing_by_url,
                    default_ts=default_ts,
                )
                seen_urls.add(canonical)
                if thumb:
                    kept_thumbs.add(thumb)
                new_items.append(note)
                added += 1

            for old in existing_items:
                if old.thumbnail_path and old.thumbnail_path not in kept_thumbs:
                    self._storage.delete_thumbnail(old.thumbnail_path)

            return enforce_pin_groups(new_items), added, skipped

        current_items = list(existing_items)
        seen_urls = set(existing_by_url.keys())
        to_insert: list[FieldNote] = []
        for idx, entry in enumerate(incoming):
            canonical = canonicalize_url(entry.url)
            if canonical in seen_urls:
                skipped += 1
                continue
            default_ts = (base_time - timedelta(seconds=idx)).isoformat()
            note, _ = self._notes._build_imported_note(  # noqa: SLF001
                entry,
                existing_by_url=existing_by_url,
                default_ts=default_ts,
            )
            seen_urls.add(canonical)
            to_insert.append(note)
            added += 1

        for note in reversed(to_insert):
            current_items = insert_new_card(current_items, note)
        return current_items, added, skipped

    def import_config(self, payload: PortfolioConfigImportRequest) -> dict[str, Any]:
        """Apply any provided sections and publish site-config + feed ONCE."""
        base_time = datetime.now(UTC)
        current_cfg = self._storage.load_site_config()
        current_notes = self._storage.load_items()

        profile_updated = False
        craft_updated = False
        repos_added = 0
        repos_skipped = 0
        notes_added = 0
        notes_skipped = 0

        next_profile = current_cfg.profile
        next_craft = current_cfg.craft
        next_repos = current_cfg.repos
        next_notes = current_notes

        if payload.profile is not None:
            next_profile = payload.profile
            profile_updated = True

        if payload.craft is not None:
            next_craft = payload.craft
            craft_updated = True

        if payload.repos is not None:
            next_repos, repos_added, repos_skipped = _merge_or_replace_repos(
                existing=self._repos.list_repos(),
                incoming=payload.repos,
                mode=payload.mode,
                base_time=base_time,
            )

        if payload.notes is not None:
            next_notes, notes_added, notes_skipped = self._apply_notes(
                existing_items=current_notes,
                incoming=payload.notes,
                mode=payload.mode,
                base_time=base_time,
            )

        manifest = self._storage.publish_all(
            items=next_notes,
            site_config=SiteConfigBundle(
                profile=next_profile,
                craft=next_craft,
                repos=next_repos,
            ),
            page_size=self._settings.notes.page_size,
        )
        return {
            "profile_updated": profile_updated,
            "craft_updated": craft_updated,
            "repos_added": repos_added,
            "repos_skipped": repos_skipped,
            "notes_added": notes_added,
            "notes_skipped": notes_skipped,
            "manifest": manifest.model_dump(),
        }
