from __future__ import annotations

import html
import base64
import binascii
import logging
import os
import secrets
import shutil
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from desktop.paths import get_app_data_dir, get_bundle_dir

if TYPE_CHECKING:
    import uvicorn


APP_TITLE = "WriteProof"
STARTUP_TIMEOUT_SECONDS = 15.0


class DesktopApi:
    def __init__(self):
        self.window = None

    def save_file(self, filename: str, encoded_content: str) -> bool:
        import webview

        if not self.window or Path(filename).name != filename:
            return False
        suffix = Path(filename).suffix.lower()
        if suffix not in {".docx", ".pdf"}:
            return False
        try:
            content = base64.b64decode(encoded_content, validate=True)
        except (ValueError, binascii.Error):
            return False
        if len(content) > 10 * 1024 * 1024:
            return False
        file_types = (
            f"{suffix.upper()[1:]} files (*{suffix})",
        )
        selected = self.window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=filename,
            file_types=file_types,
        )
        if not selected:
            return False
        destination = Path(selected[0] if isinstance(selected, list) else selected)
        destination.write_bytes(content)
        return True


def ensure_admin_key(env_file: Path) -> None:
    lines = env_file.read_text(encoding="utf-8").splitlines()
    admin_key = ""
    key_index = None
    for index, line in enumerate(lines):
        if line.startswith("ADMIN_API_KEY="):
            key_index = index
            admin_key = line.split("=", 1)[1].strip().strip("\"'")
            break
    if (
        len(admin_key) >= 40
        and admin_key != "replace-with-at-least-40-random-characters"
    ):
        return

    generated_key = secrets.token_urlsafe(32)
    key_line = f"ADMIN_API_KEY={generated_key}"
    if key_index is None:
        lines.append(key_line)
    else:
        lines[key_index] = key_line
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if os.name != "nt":
        env_file.chmod(0o600)


def configure_logging() -> Path:
    log_file = get_app_data_dir() / "app.log"
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        force=True,
    )
    return log_file


def prepare_environment() -> tuple[Path, Path]:
    app_data_dir = get_app_data_dir()
    env_file = app_data_dir / ".env"
    if not env_file.exists():
        shutil.copyfile(get_bundle_dir() / ".env.example", env_file)
    ensure_admin_key(env_file)

    database_file = app_data_dir / "writing_feedback.db"
    os.environ["WFA_ENV_FILE"] = str(env_file)
    os.environ["DATABASE_URL"] = f"sqlite:///{database_file}"
    os.environ["WFA_DESKTOP_TOKEN"] = secrets.token_urlsafe(32)
    os.environ["WFA_DESKTOP"] = "1"

    from backend.config import Settings

    Settings(_env_file=env_file, database_url=f"sqlite:///{database_file}")
    return env_file, database_file


def find_free_port() -> int:
    # Closing the reservation creates a tiny race, but avoids assigning a fixed port.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def wait_until_ready(
    port: int,
    thread: threading.Thread,
    failures: list[BaseException],
    timeout: float = STARTUP_TIMEOUT_SECONDS,
) -> None:
    deadline = time.monotonic() + timeout
    health_url = f"http://127.0.0.1:{port}/v1/health"
    while time.monotonic() < deadline:
        if failures:
            raise RuntimeError("The backend failed to start") from failures[0]
        if not thread.is_alive():
            raise RuntimeError("The backend stopped during startup")
        try:
            with urllib.request.urlopen(health_url, timeout=0.5) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.1)
    raise TimeoutError("The backend did not become ready in time")


def start_backend(port: int) -> tuple["uvicorn.Server", threading.Thread, list[BaseException]]:
    import uvicorn

    from backend.main import app

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="info",
    )
    server = uvicorn.Server(config)
    failures: list[BaseException] = []

    def run_server() -> None:
        try:
            server.run()
        except BaseException as exc:
            failures.append(exc)
            logging.getLogger(__name__).exception("Backend server stopped unexpectedly")

    thread = threading.Thread(target=run_server, name="backend-server", daemon=True)
    thread.start()
    wait_until_ready(port, thread, failures)
    return server, thread, failures


def show_error(message: str) -> None:
    import webview

    escaped_message = html.escape(message)
    document = f"""<!doctype html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="utf-8">
  <title>{APP_TITLE}</title>
  <style>
    body {{ font-family: Tahoma, sans-serif; background: #f7f8fa; color: #14213d;
            display: grid; min-height: 92vh; place-items: center; margin: 0; }}
    main {{ width: min(620px, 86vw); padding: 28px; border-radius: 16px;
             background: white; box-shadow: 0 14px 45px #14213d22; }}
    h1 {{ color: #9b2226; }} p {{ line-height: 1.9; white-space: pre-wrap; }}
  </style>
</head>
<body><main><h1>راه‌اندازی انجام نشد</h1><p>{escaped_message}</p></main></body>
</html>"""
    webview.create_window(APP_TITLE, html=document, width=720, height=420)
    webview.start()


def run() -> int:
    log_file = configure_logging()
    server = None
    thread = None
    try:
        prepare_environment()
        port = find_free_port()
        server, thread, _ = start_backend(port)

        import webview

        desktop_api = DesktopApi()
        window = webview.create_window(
            APP_TITLE,
            f"http://127.0.0.1:{port}/?desktop_token="
            f"{os.environ['WFA_DESKTOP_TOKEN']}",
            width=1180,
            height=820,
            min_size=(760, 540),
            js_api=desktop_api,
        )
        desktop_api.window = window
        webview.start()
        return 0
    except Exception:
        logging.getLogger(__name__).exception("Desktop application failed")
        show_error(
            "برنامه نتوانست سرویس داخلی را راه‌اندازی کند.\n"
            f"جزئیات خطا در فایل گزارش ثبت شد:\n{log_file}"
        )
        return 1
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=10)


if __name__ == "__main__":
    sys.exit(run())

