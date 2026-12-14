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
<meta name="theme-color" content="#050506">
<meta name="color-scheme" content="dark">
<title>{title} - Install</title>
<style>
  :root {{
    --bg: #050506;
    --panel: #0c0c0e;
    --line: #1b1b1f;
    --text: #f2f2f3;
    --muted: #7d7d85;
    --soft: #d4d4d8;
    --ok: #8ee6b0;
  }}
  * {{ box-sizing: border-box; -webkit-tap-highlight-color: transparent; }}
  html, body {{ margin: 0; min-height: 100%; background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI", Roboto, sans-serif;
    -webkit-font-smoothing: antialiased; overflow-x: hidden; }}
  .bg {{ position: fixed; inset: 0; overflow: hidden; pointer-events: none; }}
  .orb {{ position: absolute; border-radius: 50%; filter: blur(72px); opacity: .7;
    will-change: transform; }}
  .o1 {{ width: 72vw; height: 72vw; max-width: 540px; max-height: 540px;
    left: -18%; top: -22%;
    background: radial-gradient(circle at 35% 35%, #2a2c38 0%, rgba(8,8,10,0) 68%);
    animation: orb1 19s ease-in-out infinite alternate; }}
  .o2 {{ width: 66vw; height: 66vw; max-width: 480px; max-height: 480px;
    right: -22%; top: 18%;
    background: radial-gradient(circle at 55% 45%, #1b2429 0%, rgba(8,8,10,0) 68%);
    animation: orb2 24s ease-in-out infinite alternate; }}
  .o3 {{ width: 62vw; height: 62vw; max-width: 440px; max-height: 440px;
    left: 12%; bottom: -28%;
    background: radial-gradient(circle at 50% 50%, #211d1c 0%, rgba(8,8,10,0) 68%);
    animation: orb3 28s ease-in-out infinite alternate; }}
  .grid {{ position: absolute; inset: -30px 0 0 0;
    background-image: radial-gradient(rgba(255,255,255,.065) .6px, transparent .6px);
    background-size: 26px 26px;
    -webkit-mask-image: radial-gradient(ellipse 75% 65% at 50% 45%, rgba(0,0,0,.8), transparent 78%);
    mask-image: radial-gradient(ellipse 75% 65% at 50% 45%, rgba(0,0,0,.8), transparent 78%);
    animation: gridDrift 32s linear infinite; }}
  .glow {{ position: absolute; width: 1px; height: 1px; border-radius: 50%; top: 50%; left: 50%;
    box-shadow: 0 0 140px 90px rgba(255,255,255,.035);
    animation: breathe 9s ease-in-out infinite alternate; }}
  .wrap {{ position: relative; min-height: 100vh; min-height: 100dvh; display: flex;
    align-items: center; justify-content: center;
    padding: calc(22px + env(safe-area-inset-top)) 18px calc(22px + env(safe-area-inset-bottom)); }}
  .card {{ width: 100%; max-width: 400px; background: linear-gradient(180deg, rgba(15,15,18,.84), rgba(9,9,11,.92));
    -webkit-backdrop-filter: blur(18px) saturate(115%); backdrop-filter: blur(18px) saturate(115%);
    border: 1px solid rgba(255,255,255,.065); border-radius: 26px; padding: 26px 22px 22px;
    box-shadow: 0 24px 80px rgba(0,0,0,.65), inset 0 1px 0 rgba(255,255,255,.045);
    animation: rise .6s cubic-bezier(.2,.7,.2,1) both; }}
  .icon {{ width: 58px; height: 58px; border-radius: 18px; display: grid; place-items: center;
    background: #121216; border: 1px solid #202026; margin-bottom: 18px;
    animation: pop .5s .08s cubic-bezier(.2,.7,.2,1) both; }}
  .icon svg {{ width: 26px; height: 26px; }}
  .eyebrow {{ margin: 0 0 7px; color: #6f6f78; font-size: 10.5px; letter-spacing: .12em;
    text-transform: uppercase; }}
  h1 {{ font-size: 23px; line-height: 1.2; margin: 0 0 8px; font-weight: 650;
    letter-spacing: -.02em; word-break: break-word; }}
  .sub {{ color: var(--muted); font-size: 13px; line-height: 1.5; margin: 0 0 18px; }}
  .meta {{ border: 1px solid var(--line); background: #08080a; border-radius: 16px;
    padding: 2px 14px; margin: 0 0 20px; }}
  .row {{ display: flex; justify-content: space-between; gap: 14px; padding: 10px 0;
    border-bottom: 1px solid #151518; font-size: 12.5px; line-height: 1.35; }}
  .row:last-child {{ border-bottom: 0; }}
  .row .k {{ color: var(--muted); flex: 0 0 auto; }}
  .row .v {{ color: var(--soft); text-align: right; word-break: break-word;
    font-variant-numeric: tabular-nums; }}
  .status {{ display: inline-flex; align-items: center; gap: 6px; }}
  .dot {{ width: 6px; height: 6px; border-radius: 50%; background: var(--ok);
    box-shadow: 0 0 0 0 rgba(142,230,176,.35); animation: pulse 2.6s ease-out infinite; }}
  .install {{ position: relative; display: flex; align-items: center; justify-content: center;
    gap: 8px; width: 100%; border: 0; border-radius: 15px; padding: 15px 16px;
    background: #f4f4f5; color: #09090b; font-family: inherit; font-size: 15.5px; font-weight: 650;
    cursor: pointer; overflow: hidden; transition: transform .15s ease, background .2s ease;
    animation: rise .5s .16s cubic-bezier(.2,.7,.2,1) both; }}
  .install::after {{ content: ""; position: absolute; inset: 0; pointer-events: none;
    background: linear-gradient(110deg, transparent 25%, rgba(255,255,255,.65) 50%, transparent 75%);
    transform: translateX(-110%); animation: sheen 3.4s ease-in-out 1.1s infinite; }}
  .install:active {{ transform: scale(.975); background: #e4e4e7; }}
  .install svg {{ width: 17px; height: 17px; }}
  .link {{ display: block; text-align: center; margin-top: 14px; color: #6f6f78;
    font-size: 12.5px; text-decoration: none; transition: color .2s ease; }}
  .link:hover, .link:active {{ color: #c4c4ca; }}
  .foot {{ margin: 16px 0 0; text-align: center; color: #4d4d55; font-size: 11px; }}
  @keyframes rise {{ from {{ opacity: 0; transform: translateY(12px); }}
    to {{ opacity: 1; transform: translateY(0); }} }}
  @keyframes pop {{ from {{ opacity: 0; transform: scale(.9); }}
    to {{ opacity: 1; transform: scale(1); }} }}
  @keyframes orb1 {{ from {{ transform: translate3d(-5%,-4%,0) scale(1); }}
    to {{ transform: translate3d(11%,9%,0) scale(1.16); }} }}
  @keyframes orb2 {{ from {{ transform: translate3d(5%,4%,0) scale(1.08); }}
    to {{ transform: translate3d(-11%,-8%,0) scale(.95); }} }}
  @keyframes orb3 {{ from {{ transform: translate3d(-4%,5%,0) scale(.98); }}
    to {{ transform: translate3d(8%,-9%,0) scale(1.12); }} }}
  @keyframes gridDrift {{ to {{ transform: translate3d(0,-26px,0); }} }}
  @keyframes breathe {{ from {{ opacity: .55; transform: translate(-50%,-50%) scale(.9); }}
    to {{ opacity: 1; transform: translate(-50%,-50%) scale(1.25); }} }}
  @keyframes sheen {{ 0%,55% {{ transform: translateX(-110%); }}
    85%,100% {{ transform: translateX(110%); }} }}
  @keyframes pulse {{ 0% {{ box-shadow: 0 0 0 0 rgba(142,230,176,.35); }}
    70% {{ box-shadow: 0 0 0 7px rgba(142,230,176,0); }}
    100% {{ box-shadow: 0 0 0 0 rgba(142,230,176,0); }} }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  }}
</style>
</head>
<body>
<div class="bg" aria-hidden="true">
  <span class="orb o1"></span>
  <span class="orb o2"></span>
  <span class="orb o3"></span>
  <span class="grid"></span>
  <span class="glow"></span>
</div>
<div class="wrap">
  <main class="card">
    <div class="icon">
      <svg viewBox="0 0 24 24" fill="none" stroke="#f2f2f3" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 3v12m0 0 4.5-4.5M12 15l-4.5-4.5M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>
      </svg>
    </div>
    <p class="eyebrow">Signed build</p>
    <h1>{title}</h1>
    <p class="sub">Ready to install on your device.</p>
    <div class="meta">
      <div class="row"><span class="k">Bundle ID</span><span class="v">{bundle_id}</span></div>
      <div class="row"><span class="k">Version</span><span class="v">{version}</span></div>
      <div class="row"><span class="k">Size</span><span class="v">{size}</span></div>
      <div class="row"><span class="k">Status</span><span class="v status"><span class="dot"></span>Signed</span></div>
    </div>
    <button class="install" id="install" type="button">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 4v11m0 0 4-4m-4 4-4-4M5 20h14"/>
      </svg>
      Install
    </button>
    <a class="link" href="{ipa_url}">Download IPA</a>
    <p class="foot">If installation does not start, tap Install again.</p>
  </main>
</div>
<script>
  (function () {{
    var target = {redirect_js};
    var button = document.getElementById("install");
    button.addEventListener("click", function () {{
      button.style.transform = "scale(.97)";
      window.setTimeout(function () {{ button.style.transform = ""; }}, 140);
      window.location.href = target;
    }});
  }})();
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
    page = _PAGE_TEMPLATE.format(
        title=html.escape(app_name),
        bundle_id=html.escape(bundle_id),
        version=html.escape(version),
        size=html.escape(_size_label(ipa_path.stat().st_size)),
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
