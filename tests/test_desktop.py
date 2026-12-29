from __future__ import annotations

import os
import socket
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from desktop import paths
from desktop import secrets as desktop_secrets
from desktop.launcher import (
    DesktopApi,
    find_free_port,
    prepare_environment,
    run,
)


def test_app_data_directory_uses_windows_appdata(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(
        paths,
        "os",
        SimpleNamespace(name="nt", environ={"APPDATA": str(tmp_path)}),
    )

    assert paths.get_app_data_dir() == tmp_path / "WriteProof"


def test_app_data_directory_uses_macos_application_support(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(paths, "os", SimpleNamespace(name="posix", environ={}))
    monkeypatch.setattr(paths, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    assert paths.get_app_data_dir() == (
        tmp_path / "Library" / "Application Support" / "WriteProof"
    )


def test_find_free_port_returns_bindable_port() -> None:
    port = find_free_port()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", port))


def test_prepare_environment_copies_example_on_first_run(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    bundle_dir = tmp_path / "bundle"
    bundle_dir.mkdir()
    (bundle_dir / ".env.example").write_text(
        "ADMIN_API_KEY=placeholder\n",
        encoding="utf-8",
    )
    app_data_dir = tmp_path / "data"
    monkeypatch.setattr("desktop.launcher.get_bundle_dir", lambda: bundle_dir)
    monkeypatch.setattr("desktop.launcher.get_app_data_dir", lambda: app_data_dir)
    app_data_dir.mkdir()

    env_file, database_file = prepare_environment()

    stored_env = (app_data_dir / ".env").read_text(encoding="utf-8")
    assert env_file == app_data_dir / ".env"
    assert database_file == app_data_dir / "writing_feedback.db"
    assert "ADMIN_API_KEY=placeholder" not in stored_env
    assert len(stored_env.split("=", 1)[1].strip()) >= 40
    assert os.environ["WFA_DESKTOP_TOKEN"]


def test_prepare_environment_forces_database_into_app_data(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    bundle_dir = tmp_path / "bundle"
    bundle_dir.mkdir()
    app_data_dir = tmp_path / "data"
    app_data_dir.mkdir()
    (app_data_dir / ".env").write_text(
        "\n".join(
            [
                "ENV=prod",
                f"ADMIN_API_KEY={'a' * 40}",
                "LLM_API_KEY=provider-key",
                "DATABASE_URL=sqlite:///unsafe.db",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("desktop.launcher.get_bundle_dir", lambda: bundle_dir)
    monkeypatch.setattr("desktop.launcher.get_app_data_dir", lambda: app_data_dir)

    env_file, database_file = prepare_environment()

    assert env_file == app_data_dir / ".env"
    assert database_file == app_data_dir / "writing_feedback.db"
    assert os.environ["WFA_ENV_FILE"] == str(env_file)
    assert os.environ["DATABASE_URL"] == f"sqlite:///{database_file}"
    assert os.environ["DATABASE_URL"] != "sqlite:///unsafe.db"


def test_run_stops_backend_after_window_closes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    class FakeServer:
        should_exit = False

    class FakeThread:
        joined_with: float | None = None

        def join(self, timeout: float) -> None:
            self.joined_with = timeout

    created_windows: list[tuple[str, Any]] = []
    fake_webview = SimpleNamespace(
        create_window=lambda title, url, **kwargs: created_windows.append((title, url)),
        start=lambda: None,
    )
    server = FakeServer()
    thread = FakeThread()
    monkeypatch.setitem(sys.modules, "webview", fake_webview)
    monkeypatch.setattr("desktop.launcher.configure_logging", lambda: tmp_path / "app.log")
    monkeypatch.setattr(
        "desktop.launcher.prepare_environment",
        lambda: (tmp_path / ".env", tmp_path / "writing_feedback.db"),
    )
    monkeypatch.setattr("desktop.launcher.find_free_port", lambda: 54321)
    monkeypatch.setattr(
        "desktop.launcher.start_backend",
        lambda port: (server, thread, []),
    )
    monkeypatch.setenv("WFA_DESKTOP_TOKEN", "desktop-session-token")

    assert run() == 0
    assert created_windows[0] == (
        "WriteProof",
        "http://127.0.0.1:54321/?desktop_token=desktop-session-token",
    )
    assert server.should_exit is True
    assert thread.joined_with == 10


def test_desktop_secret_is_stored_outside_database(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("WFA_DESKTOP", "1")
    monkeypatch.setattr(desktop_secrets.os.sys, "platform", "linux")
    monkeypatch.setattr(desktop_secrets.sys, "platform", "linux")
    monkeypatch.setattr(
        desktop_secrets,
        "get_app_data_dir",
        lambda: tmp_path,
    )

    desktop_secrets.set_llm_api_key("another-user-secret-9876")

    assert desktop_secrets.get_llm_api_key() == "another-user-secret-9876"
    assert desktop_secrets.mask_llm_api_key(
        desktop_secrets.get_llm_api_key()
    ) == "********9876"


def test_desktop_api_saves_only_supported_file_type(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    destination = tmp_path / "corrected.pdf"

    class FakeWindow:
        def create_file_dialog(self, *args, **kwargs):
            return [str(destination)]

    api = DesktopApi()
    api.window = FakeWindow()
    encoded = "JVBERi0xLjQK"

    assert api.save_file("report.pdf", encoded) is True
    assert destination.read_bytes() == b"%PDF-1.4\n"
    assert api.save_file("report.exe", encoded) is False
    assert api.save_file("../report.pdf", encoded) is False
