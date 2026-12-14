"""Domain service for Field Notes CRUD, preview fetching, and static feed publishing."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.notes_models import (
    FieldNote,
    FieldNoteCreateRequest,
    FieldNotesManifest,
    FieldNoteUpdateRequest,
    LinkPreviewResponse,
)
from portfolio_api.data.notes_storage import NotesStorage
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
        """Fetch preview/thumbnail, store in content storage, and republish feed pages."""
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
            created_at=now_iso,
            updated_at=now_iso,
        )

        items = [item for item in self._storage.load_items() if item.id != note.id]
        items.insert(0, note)
        items.sort(key=lambda item: item.created_at, reverse=True)
        manifest = self._storage.publish_feed(items, self._settings.notes.page_size)
        return note, manifest

    def update_note(
        self,
        note_id: str,
        payload: FieldNoteUpdateRequest,
    ) -> tuple[FieldNote, FieldNotesManifest]:
        """Update an existing Field Note and republish static feed pages."""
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
                "updated_at": datetime.now(UTC).isoformat(),
            }
        )
        items[target_index] = updated
        manifest = self._storage.publish_feed(items, self._settings.notes.page_size)
        return updated, manifest

    def delete_note(self, note_id: str) -> FieldNotesManifest:
        """Delete a Field Note and its cached thumbnail, then republish feed pages."""
        items = self._storage.load_items()
        target = next((item for item in items if item.id == note_id), None)
        if target is None:
            raise NoteNotFoundError(f"Field note '{note_id}' not found.")

        self._storage.delete_thumbnail(target.thumbnail_path)
        remaining = [item for item in items if item.id != note_id]
        return self._storage.publish_feed(remaining, self._settings.notes.page_size)
