"""Domain service for Field Notes CRUD, pinning, ordering, and import/export."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.notes_models import (
    FieldNote,
    FieldNoteCreateRequest,
    FieldNoteImportItem,
    FieldNotesImportRequest,
    FieldNotesManifest,
    FieldNoteUpdateRequest,
    LinkPreviewResponse,
)
from portfolio_api.data.notes_storage import NotesStorage
from portfolio_api.logic.card_ordering import (
    enforce_pin_groups,
    insert_new_card,
    reorder_cards,
    reposition_on_pin_toggle,
)
from portfolio_api.logic.link_preview import (
    LinkPreviewData,
    canonicalize_url,
    fetch_link_preview,
)


class NoteNotFoundError(LookupError):
    """Raised when a Field Note ID does not exist."""


PreviewFetcher = Callable[[str, int], LinkPreviewData]


def _default_preview_fetcher(url: str, timeout: int) -> LinkPreviewData:
    return fetch_link_preview(url, timeout=timeout)


def _extract_domain(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host.removeprefix("www.") or "link"


class NotesService:
    """Manages Field Notes stored in S3 or local filesystem without a database."""

    def __init__(
        self,
        *,
        settings: AppSettings,
        storage: NotesStorage,
        preview_fetcher: PreviewFetcher | None = None,
    ) -> None:
        self._settings = settings
        self._storage = storage
        self._fetch_preview = preview_fetcher or _default_preview_fetcher

    def preview_url(self, raw_url: str) -> LinkPreviewResponse:
        """Fetch sanitized metadata and preview image URL for an owner-pasted link."""
        preview = self._fetch_preview(raw_url, self._settings.notes.fetch_timeout_seconds)
        return LinkPreviewResponse(
            url=preview.url,
            title=preview.title,
            summary=preview.summary,
            domain=preview.domain,
            kind=preview.kind,  # type: ignore[arg-type]
            thumbnail_preview_url=preview.thumbnail_url,
        )

    def create_note(
        self,
        payload: FieldNoteCreateRequest,
        *,
        created_at: str | None = None,
    ) -> tuple[FieldNote, FieldNotesManifest]:
        """Fetch preview/thumbnail, insert newest-first in pin group, and republish feed."""
        preview = self._fetch_preview(payload.url, self._settings.notes.fetch_timeout_seconds)
        note_id = uuid.uuid4().hex[:12]
        now_iso = created_at or datetime.now(UTC).isoformat()

        thumbnail_path: str | None = None
        if (
            preview.thumbnail_bytes
            and preview.thumbnail_ext
            and preview.thumbnail_content_type
        ):
            thumbnail_path = self._storage.save_thumbnail(
                note_id=note_id,
                ext=preview.thumbnail_ext,
                data=preview.thumbnail_bytes,
                content_type=preview.thumbnail_content_type,
            )

        note = FieldNote(
            id=note_id,
            url=canonicalize_url(preview.url),
            title=(payload.title or preview.title)[:240],
            summary=(payload.summary or preview.summary)[:500],
            note=payload.note,
            domain=preview.domain,
            tags=payload.tags,
            kind=preview.kind,  # type: ignore[arg-type]
            thumbnail_path=thumbnail_path,
            pinned=payload.pinned,
            created_at=now_iso,
            updated_at=now_iso,
        )

        items = insert_new_card(self._storage.load_items(), note)
        manifest = self._storage.publish_feed(items, self._settings.notes.page_size)
        return note, manifest

    def update_note(
        self,
        note_id: str,
        payload: FieldNoteUpdateRequest,
    ) -> tuple[FieldNote, FieldNotesManifest]:
        """Update an existing Field Note (including pin state) and republish feed pages."""
        items = self._storage.load_items()
        target_index = next((idx for idx, item in enumerate(items) if item.id == note_id), None)
        if target_index is None:
            raise NoteNotFoundError(f"Field note '{note_id}' not found.")

        existing = items[target_index]
        updated = existing.model_copy(
            update={
                "title": payload.title if payload.title is not None else existing.title,
                "summary": payload.summary if payload.summary is not None else existing.summary,
                "note": payload.note if payload.note is not None else existing.note,
                "tags": payload.tags if payload.tags is not None else existing.tags,
                "pinned": payload.pinned if payload.pinned is not None else existing.pinned,
                "updated_at": datetime.now(UTC).isoformat(),
            }
        )
        reordered = reposition_on_pin_toggle(items, updated, was_pinned=existing.pinned)
        manifest = self._storage.publish_feed(reordered, self._settings.notes.page_size)
        return updated, manifest

    def reorder_notes(self, ordered_ids: list[str]) -> FieldNotesManifest:
        """Persist a manual Field Notes order while keeping pinned notes first."""
        items = reorder_cards(self._storage.load_items(), ordered_ids)
        return self._storage.publish_feed(items, self._settings.notes.page_size)

    def delete_note(self, note_id: str) -> FieldNotesManifest:
        """Delete a Field Note and its cached thumbnail, then republish feed pages."""
        items = self._storage.load_items()
        target = next((item for item in items if item.id == note_id), None)
        if target is None:
            raise NoteNotFoundError(f"Field note '{note_id}' not found.")

        self._storage.delete_thumbnail(target.thumbnail_path)
        remaining = [item for item in items if item.id != note_id]
        return self._storage.publish_feed(remaining, self._settings.notes.page_size)

    def export_notes(self) -> list[dict[str, Any]]:
        """Export all Field Notes in canonical order as portable dicts."""
        return [
            {
                "url": item.url,
                "title": item.title,
                "summary": item.summary,
                "note": item.note,
                "domain": item.domain,
                "tags": list(item.tags),
                "kind": item.kind,
                "pinned": item.pinned,
                "created_at": item.created_at,
                "updated_at": item.updated_at,
            }
            for item in self._storage.load_items()
        ]

    def _build_imported_note(
        self,
        entry: FieldNoteImportItem,
        *,
        existing_by_url: dict[str, FieldNote],
        default_ts: str,
    ) -> tuple[FieldNote, str | None]:
        """Materialize a single imported FieldNote, reusing thumbnails or falling back cleanly."""
        canonical = canonicalize_url(entry.url)
        existing = existing_by_url.get(canonical)
        note_id = existing.id if existing else uuid.uuid4().hex[:12]
        created_at = entry.created_at or default_ts
        updated_at = entry.updated_at or created_at

        reused_thumb = existing.thumbnail_path if existing else None
        if reused_thumb:
            return (
                FieldNote(
                    id=note_id,
                    url=canonical,
                    title=(entry.title or existing.title)[:240],  # type: ignore[union-attr]
                    summary=(entry.summary or existing.summary)[:500],  # type: ignore[union-attr]
                    note=entry.note,
                    domain=entry.domain or existing.domain,  # type: ignore[union-attr]
                    tags=entry.tags,
                    kind=entry.kind or existing.kind,  # type: ignore[union-attr]
                    thumbnail_path=reused_thumb,
                    pinned=entry.pinned,
                    created_at=created_at,
                    updated_at=updated_at,
                ),
                reused_thumb,
            )

        thumbnail_path: str | None = None
        try:
            preview = self._fetch_preview(canonical, self._settings.notes.fetch_timeout_seconds)
            canonical = canonicalize_url(preview.url)
            if (
                preview.thumbnail_bytes
                and preview.thumbnail_ext
                and preview.thumbnail_content_type
            ):
                thumbnail_path = self._storage.save_thumbnail(
                    note_id=note_id,
                    ext=preview.thumbnail_ext,
                    data=preview.thumbnail_bytes,
                    content_type=preview.thumbnail_content_type,
                )
            title = (entry.title or preview.title)[:240]
            summary = (entry.summary or preview.summary)[:500]
            domain = entry.domain or preview.domain
            kind = entry.kind or preview.kind
        except Exception:
            if not entry.title:
                raise
            title = entry.title[:240]
            summary = entry.summary[:500]
            domain = entry.domain or _extract_domain(canonical)
            kind = entry.kind or "article"

        return (
            FieldNote(
                id=note_id,
                url=canonical,
                title=title,
                summary=summary,
                note=entry.note,
                domain=domain,
                tags=entry.tags,
                kind=kind,  # type: ignore[arg-type]
                thumbnail_path=thumbnail_path,
                pinned=entry.pinned,
                created_at=created_at,
                updated_at=updated_at,
            ),
            thumbnail_path,
        )

    def import_notes(
        self,
        payload: FieldNotesImportRequest,
    ) -> tuple[int, int, FieldNotesManifest]:
        """Batch-import Field Notes (merge or replace) and publish /feed/* once."""
        existing_items = self._storage.load_items()
        existing_by_url = {canonicalize_url(item.url): item for item in existing_items}
        base_time = datetime.now(UTC)

        added = 0
        skipped = 0

        if payload.mode == "replace":
            new_items: list[FieldNote] = []
            seen_urls: set[str] = set()
            kept_thumbs: set[str] = set()
            for idx, entry in enumerate(payload.items):
                canonical = canonicalize_url(entry.url)
                if canonical in seen_urls:
                    skipped += 1
                    continue
                default_ts = (base_time - timedelta(seconds=idx)).isoformat()
                note, thumb = self._build_imported_note(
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

            final_items = enforce_pin_groups(new_items)
            manifest = self._storage.publish_feed(final_items, self._settings.notes.page_size)
            return added, skipped, manifest

        # Merge mode: skip duplicates and insert new items in reverse so JSON order is preserved.
        current_items = list(existing_items)
        seen_urls = set(existing_by_url.keys())
        to_insert: list[FieldNote] = []
        for idx, entry in enumerate(payload.items):
            canonical = canonicalize_url(entry.url)
            if canonical in seen_urls:
                skipped += 1
                continue
            default_ts = (base_time - timedelta(seconds=idx)).isoformat()
            note, _ = self._build_imported_note(
                entry,
                existing_by_url=existing_by_url,
                default_ts=default_ts,
            )
            seen_urls.add(canonical)
            to_insert.append(note)
            added += 1

        for note in reversed(to_insert):
            current_items = insert_new_card(current_items, note)

        manifest = self._storage.publish_feed(current_items, self._settings.notes.page_size)
        return added, skipped, manifest
