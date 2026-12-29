from __future__ import annotations

import os
import hashlib
import platform
import secrets
import subprocess
import sys
from pathlib import Path

from cryptography.fernet import Fernet
import base64
from desktop.paths import get_app_data_dir


SERVICE_NAME = "WriteProof"
LLM_API_KEY_ACCOUNT = "llm_api_key"


def is_desktop_mode() -> bool:
    return os.environ.get("WFA_DESKTOP") == "1"


def get_llm_api_key() -> str:
    if not is_desktop_mode():
        return ""
    protected_file = get_app_data_dir() / "llm_api_key.enc"
    secret_file = get_app_data_dir() / ".llm_install_secret"
    if not protected_file.exists() or not secret_file.exists():
        return ""
    try:
        install_secret = secret_file.read_text(encoding="utf-8").strip()
        encryption_key = derive_encryption_key(machine_identifier(), install_secret)
        decrypted = Fernet(encryption_key).decrypt(
            protected_file.read_bytes()
        )
        return decrypted.decode("utf-8").strip()
    except Exception:
        return ""


def set_llm_api_key(api_key: str) -> None:
    if not is_desktop_mode():
        return
    protected_file = get_app_data_dir() / "llm_api_key.enc"
    secret_file = get_app_data_dir() / ".llm_install_secret"
    if not api_key:
        for file in (protected_file, secret_file):
            try:
                file.unlink()
            except FileNotFoundError:
                pass
        return
    install_secret = secret_file.read_text(encoding="utf-8").strip() if secret_file.exists() else ""
    if not install_secret:
        install_secret = secrets.token_urlsafe(32)
        secret_file.write_text(install_secret, encoding="utf-8")
        if os.name != "nt":
            secret_file.chmod(0o600)
    encryption_key = derive_encryption_key(machine_identifier(), install_secret)
    protected_file.write_bytes(
        Fernet(encryption_key).encrypt(api_key.encode("utf-8"))
    )
    if os.name != "nt":
        protected_file.chmod(0o600)


def machine_identifier() -> str:
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
                check=True,
                capture_output=True,
                text=True,
            )
            for line in result.stdout.splitlines():
                if "IOPlatformUUID" in line:
                    return line.split("=", 1)[1].strip().strip('"')
        except (subprocess.SubprocessError, FileNotFoundError):
            pass
    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Cryptography",
            ) as key:
                value, _ = winreg.QueryValueEx(key, "MachineGuid")
                return str(value)
        except Exception:
            pass
    for path in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
        try:
            return Path(path).read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            continue
    return platform.node()


def derive_encryption_key(machine_id: str, install_secret: str) -> bytes:
    digest = hashlib.sha256(
        f"{machine_id}:{install_secret}".encode("utf-8")
    ).digest()
    return base64.urlsafe_b64encode(digest)


def mask_llm_api_key(api_key: str) -> str:
    if not api_key:
        return ""
    return f"{'*' * 8}{api_key[-4:]}"
