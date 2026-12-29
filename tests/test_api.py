import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

os.environ["ADMIN_API_KEY"] = "test-admin-key-" + ("a" * 40)
os.environ["LLM_API_KEY"] = "test-provider-key"
os.environ["ENV"] = "test"

from backend.api import routes
from backend.api.routes import get_analyzer, get_corrector
from backend.config import Settings, get_settings
from backend.db import session as database_session
from backend.db.models import AppSettings, ArchiveEntry, Submission
from backend.main import create_app
from backend.schemas.models import ErrorItem
from backend.services.analyzer import ErrorDetector
from backend.services.llm_client import LLMProvider, LLMProviderError
from backend.services.corrector import TextCorrector


class FakeAnalyzer(ErrorDetector):
    async def detect(
        self,
        text: str,
        language: str,
        native_language: str,
    ) -> list[ErrorItem]:
        if text == "clean":
            return []
        return [
            ErrorItem(
                original="go",
                suggestion="went",
                error_type="grammar",
                explanation="Past tense is required",
            )
        ]


class FailingAnalyzer(ErrorDetector):
    async def detect(
        self,
        text: str,
        language: str,
        native_language: str,
    ) -> list[ErrorItem]:
        raise LLMProviderError("sensitive provider response details")


class FakeCorrector(TextCorrector):
    async def correct(self, text: str, language: str) -> str:
        return "He went to school yesterday."


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    settings = Settings(
        env="test",
        admin_api_key=os.environ["ADMIN_API_KEY"],
        llm_api_key=os.environ["LLM_API_KEY"],
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
    )
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_analyzer] = lambda: FakeAnalyzer()
    app.dependency_overrides[get_corrector] = lambda: FakeCorrector()
    with TestClient(app) as test_client:
        yield test_client


def auth_headers() -> dict[str, str]:
    return {"X-API-Key": os.environ["ADMIN_API_KEY"]}


def test_health_is_public_and_versioned(client: TestClient) -> None:
    response = client.get("/v1/health")

    assert response.status_code == 200
    assert response.headers["API-Version"] == "1.0.0"
    assert response.headers["X-Correlation-Id"]
    assert response.json() == {"status": "ok", "version": "1.0.0"}


def test_correct_requires_api_key(client: TestClient) -> None:
    response = client.post(
        "/v1/correct",
        json={
            "text": "He go.",
            "language": "en",
            "native_language": "fa",
        },
    )

    assert response.status_code == 401
    assert response.json()["error_code"] == "unauthorized"


def test_correct_rejects_extra_fields(client: TestClient) -> None:
    response = client.post(
        "/v1/correct",
        headers=auth_headers(),
        json={
            "text": "He go.",
            "language": "en",
            "native_language": "fa",
            "unknown": True,
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_correct_returns_feedback_and_stores_only_hash(client: TestClient) -> None:
    original_text = "He go to school."
    response = client.post(
        "/v1/correct",
        headers=auth_headers(),
        json={
            "text": original_text,
            "language": "en",
            "native_language": "en",
            "mode": "teacher",
        },
    )

    assert response.status_code == 200
    assert response.json()["scores"]["overall_score"] == 99
    assert len(response.json()["errors"]) == 1
    assert response.headers["X-Content-Type-Options"] == "nosniff"

    assert database_session.SessionLocal is not None
    with database_session.SessionLocal() as database:
        submission = database.scalar(select(Submission))
        assert submission is not None
        assert submission.text_hash != original_text
        assert len(submission.text_hash) == 64
        assert not hasattr(submission, "text")


def test_batch_limits_requests_to_ten(client: TestClient) -> None:
    response = client.post(
        "/v1/batch",
        headers=auth_headers(),
        json={
            "texts": [str(index) for index in range(11)],
            "language": "en",
            "native_language": "fa",
        },
    )

    assert response.status_code == 422


def test_llm_failure_is_closed_and_does_not_leak_details(client: TestClient) -> None:
    client.app.dependency_overrides[get_analyzer] = lambda: FailingAnalyzer()

    response = client.post(
        "/v1/correct",
        headers=auth_headers(),
        json={
            "text": "He go.",
            "language": "en",
            "native_language": "fa",
        },
    )

    assert response.status_code == 503
    assert response.json()["error_code"] == "correction_unavailable"
    assert "sensitive" not in response.text
    assert "traceback" not in response.text.lower()


def test_settings_defaults_are_persisted_and_authenticated(client: TestClient) -> None:
    unauthorized = client.get("/v1/settings")
    response = client.get("/v1/settings", headers=auth_headers())

    assert unauthorized.status_code == 401
    assert response.status_code == 200
    assert response.json() == {
        "llm_provider": "gapgpt",
        "llm_api_key": "",
        "llm_model": "gpt-4o",
        "llm_base_url": "https://api.gapgpt.ir/v1",
        "ui_language": "en",
        "native_language": "fa",
    }

    assert database_session.SessionLocal is not None
    with database_session.SessionLocal() as database:
        stored = database.get(AppSettings, 1)
        assert stored is not None
        assert stored.llm_provider == "gapgpt"


def test_settings_mask_key_and_preserve_it_when_mask_is_submitted(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("WFA_DESKTOP", raising=False)
    payload = {
        "llm_provider": "openai",
        "llm_api_key": "super-secret-provider-key-9876",
        "llm_model": "gpt-4o",
        "llm_base_url": "https://api.openai.com/v1",
        "ui_language": "fa",
        "native_language": "en",
    }
    first = client.put("/v1/settings", headers=auth_headers(), json=payload)

    assert first.status_code == 200
    assert first.json()["llm_api_key"] == "********9876"
    assert payload["llm_api_key"] not in first.text

    payload["llm_api_key"] = first.json()["llm_api_key"]
    payload["ui_language"] = "en"
    second = client.put("/v1/settings", headers=auth_headers(), json=payload)

    assert second.status_code == 200
    with database_session.SessionLocal() as database:
        assert database.get(AppSettings, 1).llm_api_key == "super-secret-provider-key-9876"


@pytest.mark.parametrize(
    ("provider_name", "base_url", "model"),
    [
        ("gapgpt", "https://api.gapgpt.ir/v1", "claude-sonnet-5-6"),
        ("openai", "https://api.openai.com/v1", "gpt-4o"),
    ],
)
def test_settings_provider_values_drive_llm_provider(
    client: TestClient,
    provider_name: str,
    base_url: str,
    model: str,
) -> None:
    client.put(
        "/v1/settings",
        headers=auth_headers(),
        json={
            "llm_provider": provider_name,
            "llm_api_key": "gapgpt-secret",
            "llm_model": model,
            "llm_base_url": base_url,
            "ui_language": "en",
            "native_language": "fa",
        },
    )
    assert database_session.SessionLocal is not None
    with database_session.SessionLocal() as database:
        app_settings = database.get(AppSettings, 1)
        provider = routes.build_llm_provider(get_settings(), app_settings)

    assert provider._api_key == "gapgpt-secret"
    assert provider._base_url == base_url
    assert provider._model == model
    assert provider._timeout == 60.0


def test_empty_database_key_falls_back_to_environment(client: TestClient) -> None:
    settings = Settings(
        env="test",
        admin_api_key=os.environ["ADMIN_API_KEY"],
        llm_api_key="environment-fallback-key",
    )
    with database_session.SessionLocal() as database:
        provider = routes.build_llm_provider(settings, database.get(AppSettings, 1))

    assert provider._api_key == "environment-fallback-key"


@pytest.mark.parametrize(
    "unsafe_url",
    [
        "http://127.0.0.1:8000/v1",
        "http://10.0.0.10/v1",
    ],
)
def test_settings_reject_untrusted_http_base_urls(
    client: TestClient,
    unsafe_url: str,
) -> None:
    response = client.put(
        "/v1/settings",
        headers=auth_headers(),
        json={
            "llm_provider": "openai",
            "llm_api_key": "safe-test-key",
            "llm_model": "gpt-4o",
            "llm_base_url": unsafe_url,
            "ui_language": "en",
            "native_language": "fa",
        },
    )

    assert response.status_code == 422
    assert response.json()["error_code"] == "validation_error"


def test_initial_settings_preserve_environment_base_url(
    tmp_path,
) -> None:
    settings = Settings(
        env="test",
        admin_api_key=os.environ["ADMIN_API_KEY"],
        llm_api_key="test-key",
        llm_base_url="https://api.openai.com/v1",
        llm_model="gpt-4.1",
        database_url=f"sqlite:///{tmp_path / 'env.db'}",
    )
    database_session.configure_database(settings)

    with database_session.SessionLocal() as database:
        app_settings = database.get(AppSettings, 1)
        assert app_settings is not None
        assert app_settings.llm_provider == "openai"
        assert app_settings.llm_base_url == "https://api.openai.com/v1"
        assert app_settings.llm_model == "gpt-4.1"


def test_connection_test_returns_boolean_without_leaking_error(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class WorkingProvider(LLMProvider):
        async def complete(self, system_prompt: str, user_prompt: str) -> str:
            return "connected"

    monkeypatch.setattr(
        routes,
        "build_llm_provider",
        lambda settings, app_settings: WorkingProvider(),
    )

    response = client.post("/v1/settings/test", headers=auth_headers())

    assert response.status_code == 200
    assert response.json() == {"ok": True, "error": None}


def test_connection_test_reports_failure_without_throwing(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FailingProvider(LLMProvider):
        async def complete(self, system_prompt: str, user_prompt: str) -> str:
            raise LLMProviderError("provider raw failure including secrets")

    monkeypatch.setattr(
        routes,
        "build_llm_provider",
        lambda settings, app_settings: FailingProvider(),
    )

    response = client.post("/v1/settings/test", headers=auth_headers())

    assert response.status_code == 200
    assert response.json() == {
        "ok": False,
        "error": "The LLM connection could not be completed.",
    }
    assert "provider raw failure" not in response.text


def test_unsafe_persisted_provider_base_url_fails_closed(
    client: TestClient,
) -> None:
    with database_session.SessionLocal() as database:
        app_settings = database.get(AppSettings, 1)
        app_settings.llm_base_url = "http://127.0.0.1:8000/v1"
        database.commit()

    response = client.post("/v1/settings/test", headers=auth_headers())

    assert response.status_code == 200
    assert response.json()["ok"] is False
    assert "127.0.0.1" not in response.text


def test_correct_text_returns_copyable_result(client: TestClient) -> None:
    response = client.post(
        "/v1/correct-text",
        headers=auth_headers(),
        json={"text": "He go to school yesterday.", "language": "en"},
    )

    assert response.status_code == 200
    assert response.json()["corrected_text"] == "He went to school yesterday."
    assert response.json()["correlation_id"]
    assert response.json()["archive_id"]


def test_docx_export_requires_auth_and_returns_document(client: TestClient) -> None:
    unauthorized = client.post(
        "/v1/export/docx",
        json={"corrected_text": "Corrected text."},
    )
    response = client.post(
        "/v1/export/docx",
        headers=auth_headers(),
        json={"corrected_text": "Corrected text."},
    )

    assert unauthorized.status_code == 401
    assert response.status_code == 200
    assert response.content.startswith(b"PK")
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument"
    )


def test_pdf_export_returns_pdf_document(client: TestClient) -> None:
    response = client.post(
        "/v1/export/pdf",
        headers=auth_headers(),
        json={"corrected_text": "متن فارسی with mixed English."},
    )

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF-")
    assert response.headers["content-type"] == "application/pdf"


def test_archive_persists_analysis_and_correction(client: TestClient) -> None:
    analysis = client.post(
        "/v1/correct",
        headers=auth_headers(),
        json={
            "text": "He go to school.",
            "language": "en",
            "native_language": "fa",
            "mode": "student",
        },
    )
    archive_id = analysis.json()["archive_id"]
    correction = client.post(
        "/v1/correct-text",
        headers=auth_headers(),
        json={
            "text": "He go to school.",
            "language": "en",
            "archive_id": archive_id,
        },
    )

    listing = client.get("/v1/archive", headers=auth_headers())
    detail = client.get(
        f"/v1/archive/{archive_id}",
        headers=auth_headers(),
    )

    assert correction.status_code == 200
    assert correction.json()["archive_id"] == archive_id
    assert listing.status_code == 200
    assert any(item["id"] == archive_id for item in listing.json())
    assert detail.status_code == 200
    assert detail.json()["source_text"] == "He go to school."
    assert detail.json()["corrected_text"] == "He went to school yesterday."
    assert detail.json()["analysis"]["scores"]["overall_score"] == 99

    assert database_session.SessionLocal is not None
    with database_session.SessionLocal() as database:
        stored = database.get(ArchiveEntry, archive_id)
        assert stored is not None
        assert stored.source_text == "He go to school."


def test_frontend_routes_and_local_font_are_available(client: TestClient) -> None:
    root = client.get("/")
    settings = client.get("/settings")
    font = client.get("/static/fonts/Vazirmatn%5Bwght%5D.woff2")
    font_css = client.get("/static/fonts/vazirmatn.css")

    assert 'id="correction-form"' in root.text
    assert 'id="settings-form"' in settings.text
    assert 'id="model-select"' in settings.text
    assert 'id="apply-corrections"' in root.text
    assert 'id="export-docx"' in root.text
    assert 'id="export-pdf"' in root.text
    assert 'src="/static/i18n.js"' in root.text
    assert font.status_code == 200
    assert font.headers["content-type"].startswith("font/woff2")
    assert "/static/fonts/Vazirmatn[wght].woff2" in font_css.text


def test_desktop_token_bootstrap_sets_http_only_session(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WFA_DESKTOP_TOKEN", "local-desktop-token")

    bootstrap = client.get(
        "/?desktop_token=local-desktop-token",
        follow_redirects=False,
    )
    authenticated = client.get("/v1/settings")

    assert bootstrap.status_code == 303
    assert "httponly" in bootstrap.headers["set-cookie"].lower()
    assert "local-desktop-token" not in bootstrap.headers["location"]
    assert authenticated.status_code == 200

