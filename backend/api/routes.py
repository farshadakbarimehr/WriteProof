from __future__ import annotations

import hashlib
import hmac
import os
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import Settings, get_settings
from backend.db.models import AppSettings, ArchiveEntry, ErrorRecord, Submission
from backend.db.session import get_db
from backend.schemas.models import (
    BatchRequest,
    BatchResponse,
    BatchResult,
    CorrectRequest,
    CorrectResponse,
    CorrectResult,
    CorrectTextRequest,
    CorrectTextResponse,
    ArchiveDetail,
    ArchiveSummary,
    ConnectionTestResponse,
    ErrorResponse,
    HealthResponse,
    Scores,
    SettingsResponse,
    SettingsUpdate,
    ExportTextRequest,
)
from backend.services.analyzer import ErrorDetector, LLMAnalyzer
from backend.services.corrector import LLMTextCorrector, TextCorrector
from backend.services.exporter import build_docx, build_pdf
from backend.services.formatter import FeedbackFormatter, WritingFeedbackFormatter
from backend.services.llm_client import (
    LLMProvider,
    LLMProviderError,
    LLMRateLimitError,
    OpenAICompatibleProvider,
    TokenBucket,
    validate_llm_base_url,
)
from backend.services.scorer import ErrorScoreCalculator, ScoreCalculator


router = APIRouter(prefix="/v1")
llm_rate_limiter = TokenBucket(capacity=30, refill_seconds=3600)
ERROR_RESPONSES = {
    401: {"model": ErrorResponse, "description": "Authentication failed"},
    422: {"model": ErrorResponse, "description": "Request validation failed"},
    429: {"model": ErrorResponse, "description": "LLM rate limit exceeded"},
    500: {"model": ErrorResponse, "description": "Unexpected internal failure"},
    503: {"model": ErrorResponse, "description": "Correction service unavailable"},
}


def verify_api_key(
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    settings: Settings = Depends(get_settings),
) -> str:
    expected = settings.admin_api_key.get_secret_value()
    if x_api_key is not None and hmac.compare_digest(x_api_key, expected):
        return x_api_key

    desktop_token = os.environ.get("WFA_DESKTOP_TOKEN")
    desktop_session = request.cookies.get("wfa_desktop_session")
    if (
        desktop_token
        and desktop_session
        and hmac.compare_digest(desktop_session, desktop_token)
    ):
        return "desktop-session"

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={
            "error_code": "unauthorized",
            "message": "A valid X-API-Key header is required",
        },
        headers={"WWW-Authenticate": "ApiKey"},
    )


def load_app_settings(database: Session) -> AppSettings:
    app_settings = database.get(AppSettings, 1)
    if app_settings is None:
        app_settings = AppSettings(id=1)
        database.add(app_settings)
        database.flush()
    return app_settings


def build_llm_provider(
    settings: Settings,
    app_settings: AppSettings,
) -> LLMProvider:
    from desktop.secrets import get_llm_api_key, is_desktop_mode

    api_key = (
        get_llm_api_key()
        if is_desktop_mode()
        else app_settings.llm_api_key
        or settings.llm_api_key.get_secret_value().strip()
    )
    base_url = app_settings.llm_base_url or str(settings.llm_base_url)
    model = app_settings.llm_model or settings.llm_model
    return OpenAICompatibleProvider(
        api_key=api_key,
        base_url=base_url,
        model=model,
        limiter=llm_rate_limiter,
    )


def get_llm_provider(
    settings: Settings = Depends(get_settings),
    database: Session = Depends(get_db),
) -> LLMProvider:
    return build_llm_provider(settings, load_app_settings(database))


def mask_api_key(api_key: str) -> str:
    if not api_key:
        return ""
    return f"{'*' * 8}{api_key[-4:]}"


def serialize_settings(app_settings: AppSettings) -> SettingsResponse:
    from desktop.secrets import get_llm_api_key, is_desktop_mode

    api_key = (
        get_llm_api_key()
        if is_desktop_mode()
        else app_settings.llm_api_key
    )
    return SettingsResponse(
        llm_provider=app_settings.llm_provider,
        llm_api_key=mask_api_key(api_key),
        llm_model=app_settings.llm_model,
        llm_base_url=app_settings.llm_base_url,
        ui_language=app_settings.ui_language,
        native_language=app_settings.native_language,
    )


def get_analyzer(provider: LLMProvider = Depends(get_llm_provider)) -> ErrorDetector:
    return LLMAnalyzer(provider)


def get_corrector(provider: LLMProvider = Depends(get_llm_provider)) -> TextCorrector:
    return LLMTextCorrector(provider)


def get_scorer() -> ScoreCalculator:
    return ErrorScoreCalculator()


def get_formatter() -> FeedbackFormatter:
    return WritingFeedbackFormatter()


def correlation_id(request: Request) -> UUID:
    value = getattr(request.state, "correlation_id", None)
    if not isinstance(value, UUID):
        raise RuntimeError("Correlation middleware did not initialize the request")
    return value


async def analyze_text(
    request: CorrectRequest,
    analyzer: ErrorDetector,
    scorer: ScoreCalculator,
    formatter: FeedbackFormatter,
) -> CorrectResult:
    errors = await analyzer.detect(
        request.text,
        request.language,
        request.native_language,
    )
    scores = scorer.calculate(errors)
    feedback = formatter.format(
        errors=errors,
        scores=scores,
        mode=request.mode,
        native_language=request.native_language,
    )
    return CorrectResult(errors=errors, scores=scores, feedback=feedback)


def store_submission(
    database: Session,
    request: CorrectRequest,
    result: CorrectResult,
    request_correlation_id: UUID,
) -> int:
    submission = Submission(
        text_hash=hashlib.sha256(request.text.encode("utf-8")).hexdigest(),
        language=request.language,
        native_language=request.native_language,
        mode=request.mode,
        overall_score=result.scores.overall_score,
        correlation_id=str(request_correlation_id),
    )
    database.add(submission)
    database.flush()
    for error in result.errors:
        database.add(
            ErrorRecord(
                submission_id=submission.id,
                original=error.original,
                suggestion=error.suggestion,
                error_type=error.error_type,
                explanation=error.explanation,
            )
        )
    archive = ArchiveEntry(
        source_text=request.text,
        language=request.language,
        native_language=request.native_language,
        mode=request.mode,
        overall_score=result.scores.overall_score,
        analysis_json=result.model_dump_json(),
    )
    database.add(archive)
    database.flush()
    return archive.id


def archive_summary(entry: ArchiveEntry) -> ArchiveSummary:
    return ArchiveSummary(
        id=entry.id,
        preview=entry.source_text[:140],
        language=entry.language,
        native_language=entry.native_language,
        mode=entry.mode,
        overall_score=entry.overall_score,
        has_correction=bool(entry.corrected_text),
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


def archive_detail(entry: ArchiveEntry) -> ArchiveDetail:
    analysis = (
        CorrectResult.model_validate_json(entry.analysis_json)
        if entry.analysis_json
        else None
    )
    return ArchiveDetail(
        id=entry.id,
        source_text=entry.source_text,
        corrected_text=entry.corrected_text,
        language=entry.language,
        native_language=entry.native_language,
        mode=entry.mode,
        analysis=analysis,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", version="1.0.0")


@router.get(
    "/settings",
    response_model=SettingsResponse,
    responses=ERROR_RESPONSES,
)
async def get_settings_endpoint(
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
) -> SettingsResponse:
    return serialize_settings(load_app_settings(database))


@router.put(
    "/settings",
    response_model=SettingsResponse,
    responses=ERROR_RESPONSES,
)
async def update_settings(
    payload: SettingsUpdate,
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
) -> SettingsResponse:
    try:
        safe_base_url = validate_llm_base_url(str(payload.llm_base_url))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "validation_error",
                "message": str(exc),
            },
        ) from exc
    app_settings = load_app_settings(database)
    submitted_key = payload.llm_api_key.strip()
    from desktop.secrets import (
        get_llm_api_key,
        is_desktop_mode,
        mask_llm_api_key,
        set_llm_api_key,
    )

    if is_desktop_mode():
        current_key = get_llm_api_key()
        current_mask = mask_llm_api_key(current_key)
    else:
        current_mask = mask_api_key(app_settings.llm_api_key)
    if submitted_key and submitted_key != current_mask:
        if is_desktop_mode():
            set_llm_api_key(submitted_key)
            app_settings.llm_api_key = mask_llm_api_key(submitted_key)
        else:
            app_settings.llm_api_key = submitted_key
    app_settings.llm_provider = payload.llm_provider
    app_settings.llm_model = payload.llm_model
    app_settings.llm_base_url = safe_base_url
    app_settings.ui_language = payload.ui_language
    app_settings.native_language = payload.native_language
    database.commit()
    database.refresh(app_settings)
    return serialize_settings(app_settings)


@router.post(
    "/settings/test",
    response_model=ConnectionTestResponse,
    responses=ERROR_RESPONSES,
)
async def test_llm_connection(
    database: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: str = Depends(verify_api_key),
) -> ConnectionTestResponse:
    try:
        app_settings = load_app_settings(database)
        provider = build_llm_provider(settings, app_settings)
        response = await provider.complete(
            "Reply briefly to confirm that the connection works.",
            "hello",
        )
        return ConnectionTestResponse(ok=bool(response.strip()))
    except LLMRateLimitError:
        return ConnectionTestResponse(
            ok=False,
            error="The request limit has been reached. Try again later.",
        )
    except LLMProviderError:
        return ConnectionTestResponse(
            ok=False,
            error="The LLM connection could not be completed.",
        )


@router.post(
    "/correct",
    response_model=CorrectResponse,
    responses=ERROR_RESPONSES,
)
async def correct(
    payload: CorrectRequest,
    request: Request,
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
    analyzer: ErrorDetector = Depends(get_analyzer),
    scorer: ScoreCalculator = Depends(get_scorer),
    formatter: FeedbackFormatter = Depends(get_formatter),
) -> CorrectResponse:
    request_correlation_id = correlation_id(request)
    result = await analyze_text(payload, analyzer, scorer, formatter)
    archive_id = store_submission(database, payload, result, request_correlation_id)
    database.commit()
    return CorrectResponse(
        **result.model_dump(),
        correlation_id=request_correlation_id,
        archive_id=archive_id,
    )


@router.post(
    "/correct-text",
    response_model=CorrectTextResponse,
    responses=ERROR_RESPONSES,
)
async def correct_text(
    payload: CorrectTextRequest,
    request: Request,
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
    corrector: TextCorrector = Depends(get_corrector),
) -> CorrectTextResponse:
    corrected_text = await corrector.correct(payload.text, payload.language)
    archive = (
        database.get(ArchiveEntry, payload.archive_id)
        if payload.archive_id is not None
        else None
    )
    if payload.archive_id is not None and archive is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "not_found", "message": "Archive item not found"},
        )
    if archive is None:
        settings = load_app_settings(database)
        archive = ArchiveEntry(
            source_text=payload.text,
            language=payload.language,
            native_language=settings.native_language,
            mode="student",
        )
        database.add(archive)
    archive.corrected_text = corrected_text
    database.commit()
    database.refresh(archive)
    return CorrectTextResponse(
        corrected_text=corrected_text,
        correlation_id=correlation_id(request),
        archive_id=archive.id,
    )


@router.post(
    "/export/docx",
    responses=ERROR_RESPONSES,
)
async def export_docx(
    payload: ExportTextRequest,
    _: str = Depends(verify_api_key),
) -> Response:
    return Response(
        content=build_docx(payload.corrected_text),
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        headers={
            "Content-Disposition": 'attachment; filename="corrected-text.docx"'
        },
    )


@router.post(
    "/export/pdf",
    responses=ERROR_RESPONSES,
)
async def export_pdf(
    payload: ExportTextRequest,
    _: str = Depends(verify_api_key),
) -> Response:
    return Response(
        content=build_pdf(payload.corrected_text),
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="corrected-text.pdf"'
        },
    )


@router.get(
    "/archive",
    response_model=list[ArchiveSummary],
    responses=ERROR_RESPONSES,
)
async def list_archive(
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
) -> list[ArchiveSummary]:
    entries = database.scalars(
        select(ArchiveEntry).order_by(ArchiveEntry.updated_at.desc())
    ).all()
    return [archive_summary(entry) for entry in entries]


@router.get(
    "/archive/{archive_id}",
    response_model=ArchiveDetail,
    responses=ERROR_RESPONSES,
)
async def get_archive_item(
    archive_id: int,
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
) -> ArchiveDetail:
    entry = database.get(ArchiveEntry, archive_id)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "not_found", "message": "Archive item not found"},
        )
    return archive_detail(entry)


@router.post(
    "/batch",
    response_model=BatchResponse,
    responses=ERROR_RESPONSES,
)
async def batch(
    payload: BatchRequest,
    request: Request,
    database: Session = Depends(get_db),
    _: str = Depends(verify_api_key),
    analyzer: ErrorDetector = Depends(get_analyzer),
    scorer: ScoreCalculator = Depends(get_scorer),
    formatter: FeedbackFormatter = Depends(get_formatter),
) -> BatchResponse:
    request_correlation_id = correlation_id(request)
    results: list[BatchResult] = []
    for index, text in enumerate(payload.texts):
        item_request = CorrectRequest(
            text=text,
            language=payload.language,
            native_language=payload.native_language,
            mode=payload.mode,
        )
        result = await analyze_text(item_request, analyzer, scorer, formatter)
        store_submission(database, item_request, result, request_correlation_id)
        results.append(BatchResult(index=index, **result.model_dump()))
    database.commit()
    return BatchResponse(
        results=results,
        correlation_id=request_correlation_id,
    )

