"""FastAPI entrypoint and Mangum Lambda handler for Contact & Field Notes API."""

from __future__ import annotations

import mimetypes
from functools import lru_cache

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from mangum import Mangum

from portfolio_api.api.auth import OwnerPrincipal, require_owner
from portfolio_api.config.settings import AppSettings, get_settings
from portfolio_api.data.mailer import (
    ContactMailer,
    LocalContactMailer,
    MailDeliveryError,
    SesContactMailer,
)
from portfolio_api.data.models import ContactRequest, ContactResponse, PowChallengeResponse
from portfolio_api.data.notes_models import (
    FieldNote,
    FieldNoteCreateRequest,
    FieldNoteUpdateRequest,
    LinkPreviewRequest,
    LinkPreviewResponse,
)
from portfolio_api.data.notes_storage import LocalNotesStorage, NotesStorage, S3NotesStorage
from portfolio_api.logic.contact_service import ContactService, SpamDetectedError
from portfolio_api.logic.link_preview import UnsafeUrlError
from portfolio_api.logic.notes_service import NoteNotFoundError, NotesService
from portfolio_api.logic.pow import PowVerificationError


@lru_cache(maxsize=1)
def _build_mailer() -> ContactMailer:
    settings = get_settings()
    if settings.mailer_backend == "ses":
        return SesContactMailer(
            region=settings.aws.region,
            sender_email=settings.contact.sender_email,
            recipient_email=settings.contact.recipient_email,
        )
    return LocalContactMailer(output_path=settings.resolved_local_data_path())


@lru_cache(maxsize=1)
def _build_notes_storage() -> NotesStorage:
    settings = get_settings()
    if settings.notes.storage_backend == "s3":
        return S3NotesStorage(
            bucket_name=settings.aws.content_bucket_name,
            region=settings.aws.region,
            cloudfront_distribution_id=settings.aws.cloudfront_distribution_id,
            cloudfront_distribution_id_ssm_param=settings.aws.cloudfront_distribution_id_ssm_param,
        )
    return LocalNotesStorage(root_dir=settings.resolved_local_content_dir())


def get_notes_storage() -> NotesStorage:
    """FastAPI dependency returning configured NotesStorage."""
    return _build_notes_storage()


def get_contact_service(settings: AppSettings = Depends(get_settings)) -> ContactService:
    """FastAPI dependency returning configured ContactService."""
    return ContactService(settings=settings, mailer=_build_mailer())


def get_notes_service(
    settings: AppSettings = Depends(get_settings),
    storage: NotesStorage = Depends(get_notes_storage),
) -> NotesService:
    """FastAPI dependency returning configured NotesService."""
    return NotesService(settings=settings, storage=storage)


def create_app(settings: AppSettings | None = None) -> FastAPI:
    """Construct configured FastAPI instance."""
    resolved = settings or get_settings()
    app = FastAPI(
        title="Pavel Stsefanovich Portfolio API",
        version="0.2.0",
        docs_url="/api/docs" if resolved.environment == "dev" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if resolved.environment == "dev" else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Dev-Owner"],
    )

    router = APIRouter(prefix="/api")

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "environment": resolved.environment}

    @router.get("/contact/challenge", response_model=PowChallengeResponse)
    def get_challenge(
        response: Response,
        service: ContactService = Depends(get_contact_service),
    ) -> PowChallengeResponse:
        response.headers["Cache-Control"] = "no-store"
        return service.issue_challenge()

    @router.post("/contact", response_model=ContactResponse)
    def post_contact(
        payload: ContactRequest,
        service: ContactService = Depends(get_contact_service),
    ) -> ContactResponse:
        try:
            return service.submit_contact(payload)
        except (PowVerificationError, SpamDetectedError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except MailDeliveryError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

    @router.get("/auth/me")
    def auth_me(owner: OwnerPrincipal = Depends(require_owner)) -> dict[str, str | bool]:
        return {
            "authenticated": True,
            "mode": owner.mode,
            "email": owner.email,
        }

    @router.post("/admin/notes/preview", response_model=LinkPreviewResponse)
    def preview_note_link(
        payload: LinkPreviewRequest,
        _owner: OwnerPrincipal = Depends(require_owner),
        service: NotesService = Depends(get_notes_service),
    ) -> LinkPreviewResponse:
        try:
            return service.preview_url(payload.url)
        except UnsafeUrlError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    @router.post("/admin/notes", status_code=status.HTTP_201_CREATED)
    def create_note(
        payload: FieldNoteCreateRequest,
        _owner: OwnerPrincipal = Depends(require_owner),
        service: NotesService = Depends(get_notes_service),
    ) -> dict[str, object]:
        try:
            note, manifest = service.create_note(payload)
            return {"note": note.model_dump(), "manifest": manifest.model_dump()}
        except UnsafeUrlError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    @router.patch("/admin/notes/{note_id}")
    def update_note(
        note_id: str,
        payload: FieldNoteUpdateRequest,
        _owner: OwnerPrincipal = Depends(require_owner),
        service: NotesService = Depends(get_notes_service),
    ) -> dict[str, object]:
        try:
            note: FieldNote
            note, manifest = service.update_note(note_id, payload)
            return {"note": note.model_dump(), "manifest": manifest.model_dump()}
        except NoteNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    @router.delete("/admin/notes/{note_id}")
    def delete_note(
        note_id: str,
        _owner: OwnerPrincipal = Depends(require_owner),
        service: NotesService = Depends(get_notes_service),
    ) -> dict[str, object]:
        try:
            manifest = service.delete_note(note_id)
            return {"deleted": note_id, "manifest": manifest.model_dump()}
        except NoteNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    app.include_router(router)

    if resolved.notes.storage_backend == "local":
        @app.get("/feed/{filename}")
        def dev_serve_feed(
            filename: str,
            storage: NotesStorage = Depends(get_notes_storage),
        ) -> Response:
            if not isinstance(storage, LocalNotesStorage):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
            try:
                content = storage.read_public_feed_file(filename)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST) from exc
            if content is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
            return Response(content=content, media_type="application/json")

        @app.get("/thumbs/{filename}")
        def dev_serve_thumb(
            filename: str,
            storage: NotesStorage = Depends(get_notes_storage),
        ) -> FileResponse:
            if not isinstance(storage, LocalNotesStorage):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
            try:
                path = storage.read_thumbnail(filename)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST) from exc
            if path is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
            media_type, _ = mimetypes.guess_type(path.name)
            return FileResponse(path, media_type=media_type or "application/octet-stream")

    return app


app = create_app()
handler = Mangum(app, lifespan="off")
