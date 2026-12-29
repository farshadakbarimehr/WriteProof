# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

project_root = Path(SPECPATH).resolve().parent

a = Analysis(
    [str(project_root / "desktop" / "launcher.py")],
    pathex=[str(project_root)],
    binaries=[],
    datas=[
        (str(project_root / "frontend"), "frontend"),
        (str(project_root / ".env.example"), "."),
    ],
    hiddenimports=[
        "uvicorn",
        "uvicorn.config",
        "uvicorn.main",
        "uvicorn.lifespan.on",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "fastapi",
        "starlette",
        "starlette.routing",
        "starlette.middleware",
        "webview",
        "webview.platforms.cocoa",
        "backend",
        "backend.main",
        "backend.config",
        "backend.api",
        "backend.api.routes",
        "backend.db",
        "backend.db.models",
        "backend.db.session",
        "backend.schemas",
        "backend.schemas.models",
        "backend.services",
        "backend.services.analyzer",
        "backend.services.corrector",
        "backend.services.exporter",
        "backend.services.formatter",
        "backend.services.llm_client",
        "backend.services.scorer",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="WriteProof",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="WriteProof",
)
app = BUNDLE(
    coll,
    name="WriteProof.app",
    icon=str(project_root / "packaging" / "icon.icns"),
    bundle_identifier="com.famhub.writeproof",
)

