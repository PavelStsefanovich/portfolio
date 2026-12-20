"""Domain service for updating the 4-item Current Craft Bento card."""

from __future__ import annotations

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.craft_models import CraftItem, CraftUpdateRequest
from portfolio_api.data.default_site_config import default_craft_items
from portfolio_api.data.notes_models import FieldNotesManifest
from portfolio_api.data.notes_storage import NotesStorage


class CraftService:
    """Manages Current Craft items persisted in feed/site-config.json and manifest.json."""

    def __init__(self, *, settings: AppSettings, storage: NotesStorage) -> None:
        self._settings = settings
        self._storage = storage

    def get_craft(self) -> list[CraftItem]:
        """Return stored Current Craft items, falling back to defaults."""
        stored = self._storage.load_craft()
        if stored is not None and len(stored) == 4:
            return stored
        return default_craft_items()

    def update_craft(
        self,
        payload: CraftUpdateRequest,
    ) -> tuple[list[CraftItem], FieldNotesManifest]:
        """Persist the 4 Current Craft items and republish manifest.json."""
        manifest = self._storage.publish_craft(payload.items, self._settings.notes.page_size)
        return payload.items, manifest
