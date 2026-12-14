import html
import json
import os
import plistlib
import secrets
import shutil
from pathlib import Path
from urllib.parse import quote

from bot import config

_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0e1116">
<title>{title} - Install</title>
<meta http-equiv="refresh" content="1;url={redirect_url}">
<style>
  html, body {{ margin: 0; height: 100%; background: #0e1116; color: #e8edf4;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  .wrap {{ min-height: 100%; display: flex; flex-direction: column; align-items: center;
    justify-content: center; padding: 24px; box-sizing: border-box; text-align: center; }}
  .card {{ width: 100%; max-width: 420px; background: #161b23; border: 1px solid #252d3a;
    border-radius: 18px; padding: 28px 22px; box-shadow: 0 12px 40px rgba(0,0,0,.45); }}
  h1 {{ font-size: 20px; margin: 0 0 6px; word-break: break-word; }}
  p {{ font-size: 14px; color: #9aa7b8; margin: 0 0 22px; }}
  a.btn {{ display: block; width: 100%; box-sizing: border-box; padding: 15px 18px;
    border-radius: 12px; background: #2f81f7; color: #fff; font-size: 17px; font-weight: 600;
    text-decoration: none; margin-bottom: 14px; }}
  a.btn:active {{ background: #2468c9; }}
  a.link {{ color: #7aa7e8; font-size: 13px; text-decoration: underline; word-break: break-all; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>{title}</h1>
    <p>Redirecting to the install dialog&hellip; If nothing happens, tap the button.</p>
    <a class="btn" href="{redirect_url}">Install</a>
    <a class="link" href="{ipa_url}">Direct IPA download</a>
  </div>
</div>
<script>
  setTimeout(function () {{ window.location.href = {redirect_js}; }}, 300);
</script>
</body>
</html>
"""


def ensure_dirs() -> None:
    for sub in ("uploads", "plists", "i"):
        (config.WEB_ROOT / sub).mkdir(parents=True, exist_ok=True)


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
    page = _PAGE_TEMPLATE.format(
        title=html.escape(app_name),
        redirect_url=html.escape(redirect_url, quote=True),
        # JSON string literal for inline <script>; only "</" needs escaping there.
        redirect_js=json.dumps(redirect_url).replace("</", "<\\/"),
        ipa_url=html.escape(ipa_url, quote=True),
    )
    _atomic_write_text(html_path, page)

    return {
        "ipa_url": ipa_url,
        "plist_url": plist_url,
        "install_url": public_url(f"i/{file_id}.html"),
        "file_id": file_id,
        "plist_path": str(plist_path),
        "html_path": str(html_path),
    }
