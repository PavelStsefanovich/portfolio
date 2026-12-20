"""Domain service for Featured Repositories CRUD, pinning, ordering, and import/export."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.default_repos import default_featured_repos
from portfolio_api.data.notes_models import FieldNotesManifest
from portfolio_api.data.notes_storage import NotesStorage
from portfolio_api.data.repos_models import (
    FeaturedRepo,
    FeaturedRepoCreateRequest,
    FeaturedReposImportRequest,
    FeaturedRepoUpdateRequest,
)
from portfolio_api.logic.card_ordering import (
    enforce_pin_groups,
    insert_new_card,
    reorder_cards,
    reposition_on_pin_toggle,
)


class RepoNotFoundError(LookupError):
    """Raised when a Featured Repository ID does not exist."""


def _normalize_repo_url(url: str) -> str:
    return url.strip().rstrip("/").lower()


class ReposService:
    """Manages Featured Repositories persisted in feed/repos.json and manifest.json."""

    def __init__(self, *, settings: AppSettings, storage: NotesStorage) -> None:
        self._settings = settings
        self._storage = storage

    def list_repos(self) -> list[FeaturedRepo]:
        """Return stored Featured Repositories, or defaults before first mutation."""
        stored = self._storage.load_repos()
        if stored is None:
            return default_featured_repos()
        return stored

    def create_repo(
        self,
        payload: FeaturedRepoCreateRequest,
        *,
        created_at: str | None = None,
    ) -> tuple[FeaturedRepo, FieldNotesManifest]:
        """Create a new Featured Repository at the top-left of its pin group."""
        now_iso = created_at or datetime.now(UTC).isoformat()
        repo = FeaturedRepo(
            id=uuid.uuid4().hex[:12],
            name=payload.name,
            language=payload.language,
            description=payload.description,
            url=payload.url,
            icon=payload.icon,
            highlights=payload.highlights,
            pinned=payload.pinned,
            created_at=now_iso,
            updated_at=now_iso,
        )
        items = insert_new_card(self.list_repos(), repo)
        manifest = self._storage.publish_repos(items, self._settings.notes.page_size)
        return repo, manifest

    def update_repo(
        self,
        repo_id: str,
        payload: FeaturedRepoUpdateRequest,
    ) -> tuple[FeaturedRepo, FieldNotesManifest]:
        """Update an existing Featured Repository (including pin state)."""
        items = self.list_repos()
        target_index = next((idx for idx, item in enumerate(items) if item.id == repo_id), None)
        if target_index is None:
            raise RepoNotFoundError(f"Featured repository '{repo_id}' not found.")

        existing = items[target_index]
        updated = existing.model_copy(
            update={
                "name": payload.name if payload.name is not None else existing.name,
                "language": payload.language if payload.language is not None else existing.language,
                "description": (
                    payload.description
                    if payload.description is not None
                    else existing.description
                ),
                "url": payload.url if payload.url is not None else existing.url,
                "icon": payload.icon if payload.icon is not None else existing.icon,
                "highlights": (
                    payload.highlights if payload.highlights is not None else existing.highlights
                ),
                "pinned": payload.pinned if payload.pinned is not None else existing.pinned,
                "updated_at": datetime.now(UTC).isoformat(),
            }
        )
        reordered = reposition_on_pin_toggle(items, updated, was_pinned=existing.pinned)
        manifest = self._storage.publish_repos(reordered, self._settings.notes.page_size)
        return updated, manifest

    def delete_repo(self, repo_id: str) -> FieldNotesManifest:
        """Delete a Featured Repository and republish manifest.json."""
        items = self.list_repos()
        if not any(item.id == repo_id for item in items):
            raise RepoNotFoundError(f"Featured repository '{repo_id}' not found.")
        remaining = [item for item in items if item.id != repo_id]
        return self._storage.publish_repos(remaining, self._settings.notes.page_size)

    def reorder_repos(self, ordered_ids: list[str]) -> FieldNotesManifest:
        """Persist manual Featured Repositories order while keeping pinned repos first."""
        items = reorder_cards(self.list_repos(), ordered_ids)
        return self._storage.publish_repos(items, self._settings.notes.page_size)

    def export_repos(self) -> list[dict[str, Any]]:
        """Export all Featured Repositories in canonical order as portable dicts."""
        return [repo.model_dump() for repo in self.list_repos()]

    def import_repos(
        self,
        payload: FeaturedReposImportRequest,
    ) -> tuple[int, int, FieldNotesManifest]:
        """Batch-import Featured Repositories (merge or replace) and publish once."""
        base_time = datetime.now(UTC)
        added = 0
        skipped = 0

        if payload.mode == "replace":
            new_items: list[FeaturedRepo] = []
            seen_urls: set[str] = set()
            seen_names: set[str] = set()
            used_ids: set[str] = set()

            for idx, entry in enumerate(payload.items):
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

            final_items = enforce_pin_groups(new_items)
            manifest = self._storage.publish_repos(final_items, self._settings.notes.page_size)
            return added, skipped, manifest

        # Merge mode: dedupe by normalized URL or lowercased name.
        current_items = self.list_repos()
        seen_urls = {_normalize_repo_url(item.url) for item in current_items}
        seen_names = {item.name.lower() for item in current_items}
        used_ids = {item.id for item in current_items}
        to_insert: list[FeaturedRepo] = []

        for idx, entry in enumerate(payload.items):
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
            current_items = insert_new_card(current_items, repo)

        manifest = self._storage.publish_repos(current_items, self._settings.notes.page_size)
        return added, skipped, manifest
