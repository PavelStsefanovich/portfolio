"""Domain service for updating editable PROFILE metadata."""

from __future__ import annotations

from portfolio_api.config.settings import AppSettings
from portfolio_api.data.default_site_config import default_profile
from portfolio_api.data.notes_models import FieldNotesManifest
from portfolio_api.data.notes_storage import NotesStorage
from portfolio_api.data.profile_models import ProfileConfig


class ProfileService:
    """Manages PROFILE metadata persisted in feed/site-config.json and manifest.json."""

    def __init__(self, *, settings: AppSettings, storage: NotesStorage) -> None:
        self._settings = settings
        self._storage = storage

    def get_profile(self) -> ProfileConfig:
        """Return stored profile metadata, falling back to repository defaults."""
        return self._storage.load_profile() or default_profile()

    def update_profile(
        self,
        payload: ProfileConfig,
    ) -> tuple[ProfileConfig, FieldNotesManifest]:
        """Persist updated PROFILE metadata and republish manifest.json."""
        manifest = self._storage.publish_profile(payload, self._settings.notes.page_size)
        return payload, manifest
