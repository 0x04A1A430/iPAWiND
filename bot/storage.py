import asyncio
import json
import logging
import os
import plistlib
import secrets
import shutil
import time
from pathlib import Path
from urllib.parse import quote

from bot import config

logger = logging.getLogger(__name__)

_WEBUI_DIST = config.BASE_DIR / "webui" / "dist"
PAGE_TTL_SECONDS = 30 * 60
_CLEANUP_SUBDIRS = ("i", "plists", "uploads")


def ensure_dirs() -> None:
    for sub in ("uploads", "plists", "i"):
        (config.WEB_ROOT / sub).mkdir(parents=True, exist_ok=True)
    _sync_webui()


def _sync_webui() -> None:
    """Copy the built Vue app assets into the static web root."""
    index = _WEBUI_DIST / "index.html"
    if not index.is_file():
        raise RuntimeError(
            f"webui build is missing at {index}; run `npm ci && npm run build` in webui/"
        )
    dest = config.WEB_ROOT / "ui"
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(index, dest / "index.html")
    os.chmod(dest / "index.html", 0o644)
    src_assets = _WEBUI_DIST / "assets"
    if src_assets.is_dir():
        dest_assets = dest / "assets"
        shutil.copytree(src_assets, dest_assets, dirs_exist_ok=True)
        for path in dest_assets.rglob("*"):
            try:
                os.chmod(path, 0o755 if path.is_dir() else 0o644)
            except OSError:
                pass


def public_url(rel: str) -> str:
    return f"{config.PUBLIC_DOMAIN}/{rel.lstrip('/')}"


def _atomic_write_text(dest: Path, text: str) -> None:
    tmp = dest.with_name(f".{dest.name}.{secrets.token_hex(4)}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.chmod(tmp, 0o644)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()


def _atomic_copy(src: Path, dest: Path) -> None:
    tmp = dest.with_name(f".{dest.name}.{secrets.token_hex(4)}.tmp")
    try:
        shutil.copyfile(src, tmp)
        os.chmod(tmp, 0o644)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()


def _size_label(num_bytes: int | float) -> str:
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def publish_signed_ipa(
    src_path: str | Path,
    app_name: str,
    bundle_id: str,
    version: str = "1.0.0",
) -> dict:
    ensure_dirs()
    src = Path(src_path)
    if not src.is_file():
        raise FileNotFoundError(f"signed ipa not found: {src}")

    file_id = secrets.token_hex(8)
    ipa_path = config.WEB_ROOT / "uploads" / f"{file_id}.ipa"
    plist_path = config.WEB_ROOT / "plists" / f"{file_id}.plist"
    html_path = config.WEB_ROOT / "i" / f"{file_id}.html"

    _atomic_copy(src, ipa_path)

    ipa_url = public_url(f"uploads/{file_id}.ipa")
    plist_url = public_url(f"plists/{file_id}.plist")

    manifest = {
        "items": [
            {
                "assets": [
                    {"kind": "software-package", "url": ipa_url},
                ],
                "metadata": {
                    "bundle-identifier": bundle_id,
                    "bundle-version": version,
                    "kind": "software",
                    "title": app_name,
                },
            }
        ]
    }
    plist_bytes = plistlib.dumps(manifest, fmt=plistlib.FMT_XML, sort_keys=False)
    _atomic_write_text(plist_path, plist_bytes.decode("utf-8"))

    redirect_url = (
        "itms-services://?action=download-manifest&url="
        + quote(plist_url, safe="")
    )

    base_html = (_WEBUI_DIST / "index.html").read_text(encoding="utf-8")
    page_config = {
        "appName": app_name,
        "bundleId": bundle_id,
        "version": version,
        "size": _size_label(ipa_path.stat().st_size),
        "ipaUrl": ipa_url,
        "installUrl": redirect_url,
    }
    config_json = json.dumps(page_config, ensure_ascii=False).replace("</", "<\\/")
    config_script = f"<script>window.__IPAWIND__ = {config_json};</script>"
    if "</head>" not in base_html:
        raise RuntimeError("webui index.html has no </head> tag")
    page = base_html.replace("</head>", config_script + "\n</head>", 1)
    _atomic_write_text(html_path, page)

    return {
        "ipa_url": ipa_url,
        "plist_url": plist_url,
        "install_url": public_url(f"i/{file_id}.html"),
        "file_id": file_id,
        "plist_path": str(plist_path),
        "html_path": str(html_path),
    }


def cleanup_expired(ttl_seconds: float = PAGE_TTL_SECONDS) -> int:
    """Delete install pages, plists and signed ipa files older than ttl."""
    now = time.time()
    removed = 0
    for sub in _CLEANUP_SUBDIRS:
        folder = config.WEB_ROOT / sub
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            if not path.is_file() or path.name.startswith("."):
                continue
            try:
                if now - path.stat().st_mtime >= ttl_seconds:
                    path.unlink(missing_ok=True)
                    removed += 1
            except OSError as exc:
                logger.debug("cleanup failed for %s: %s", path, exc)
    return removed


async def cleanup_loop(
    interval_seconds: float = 60.0, ttl_seconds: float = PAGE_TTL_SECONDS
) -> None:
    """Periodically remove expired published files (page lifetime <= 30 min)."""
    while True:
        try:
            removed = await asyncio.to_thread(cleanup_expired, ttl_seconds)
            if removed:
                logger.info("cleanup removed %s expired file(s)", removed)
        except Exception:
            logger.exception("cleanup loop failed")
        await asyncio.sleep(interval_seconds)
