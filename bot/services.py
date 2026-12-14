"""Async services: Telegram file download, zsign wrapper, certificate checker."""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
import plistlib
import re
import tempfile
import uuid
import zipfile
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from aiogram import Bot
from aiogram.types import Document

from bot import config

logger = logging.getLogger(__name__)

ZSign_TIMEOUT = 900
CHECK_CERT_TIMEOUT = 60
DOWNLOAD_TIMEOUT = 900

_INFO_PLIST_RE = re.compile(r"^Payload/[^/]+\.app/Info\.plist$")
_APP_NAME_RE = re.compile(r"AppName:\s+(.+)")
_BUNDLE_ID_RE = re.compile(r"BundleId:\s+(.+)")

ProgressCallback = Callable[[int, int], Any] | Callable[[int, int], Awaitable[Any]]


async def _run_process(
    cmd: list[str], timeout: float, cwd: Path | None = None
) -> tuple[int, str, str, bool]:
    """Run a process without shell; returns (returncode, stdout, stderr, timed_out)."""
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=str(cwd) if cwd else None,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        timed_out = False
    except asyncio.TimeoutError:
        proc.kill()
        stdout_b, stderr_b = await proc.communicate()
        timed_out = True
    stdout = stdout_b.decode("utf-8", errors="replace")
    stderr = stderr_b.decode("utf-8", errors="replace")
    return proc.returncode if proc.returncode is not None else -1, stdout, stderr, timed_out


async def download_document(
    bot: Bot,
    document: Document,
    dest_path: str | Path,
    on_progress: ProgressCallback | None = None,
) -> str:
    """Download a Telegram document to dest_path via Bot.download.

    on_progress(downloaded_bytes, total_bytes) is polled every 0.5s while the
    download runs and called once at the end; sync and async callbacks work.
    Returns the destination path as str.
    """
    dest = Path(dest_path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    total = int(getattr(document, "file_size", None) or 0)

    async def _notify(downloaded: int) -> None:
        if on_progress is None:
            return
        try:
            res = on_progress(downloaded, total)
            if inspect.isawaitable(res):
                await res
        except Exception:  # progress UI must not break the download itself
            logger.exception("on_progress callback failed")

    stop = asyncio.Event()

    async def _monitor() -> None:
        while not stop.is_set():
            try:
                size = dest.stat().st_size
            except OSError:
                size = 0
            await _notify(size)
            try:
                await asyncio.wait_for(stop.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                pass

    monitor = asyncio.create_task(_monitor()) if on_progress is not None else None
    try:
        await bot.download(document, destination=dest, timeout=DOWNLOAD_TIMEOUT)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    finally:
        stop.set()
        if monitor is not None:
            await monitor

    if not dest.is_file():
        raise RuntimeError(f"download produced no file: {dest}")
    await _notify(dest.stat().st_size)
    return str(dest)


def _read_ipa_info(ipa_path: Path) -> dict[str, str]:
    """Read name/bundle id/version from Payload/*.app/Info.plist inside the ipa."""
    try:
        with zipfile.ZipFile(ipa_path) as zf:
            for name in zf.namelist():
                if _INFO_PLIST_RE.match(name):
                    with zf.open(name) as fp:
                        plist = plistlib.load(fp)
                    return {
                        "name": str(
                            plist.get("CFBundleDisplayName")
                            or plist.get("CFBundleName")
                            or ""
                        ),
                        "bundle_id": str(plist.get("CFBundleIdentifier") or ""),
                        "version": str(plist.get("CFBundleShortVersionString") or ""),
                    }
    except (zipfile.BadZipFile, KeyError, OSError, plistlib.InvalidFileException):
        logger.exception("failed to read Info.plist from %s", ipa_path)
    return {"name": "", "bundle_id": "", "version": ""}


async def sign_ipa(
    p12_path: str | Path,
    prov_path: str | Path,
    password: str | None,
    ipa_path: str | Path,
    bundle_id: str | None = None,
    workdir: str | Path | None = None,
) -> dict[str, Any]:
    """Sign an ipa with zsign. Never raises for expected failures: returns ok=False."""
    result: dict[str, Any] = {
        "ok": False,
        "app_name": "",
        "bundle_id": "",
        "version": "",
        "signed_path": None,
        "error": None,
        "output": "",
    }

    p12 = Path(p12_path)
    prov = Path(prov_path)
    ipa = Path(ipa_path)
    for path, label in ((p12, "p12"), (prov, "provisioning profile"), (ipa, "ipa")):
        if not path.is_file():
            result["error"] = f"{label} not found: {path}"
            return result

    out_dir = Path(workdir) if workdir is not None else ipa.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"signed_{uuid.uuid4().hex[:12]}.ipa"

    cmd = [
        str(config.BASE_DIR / "tools" / "zsign"),
        "-k",
        str(p12),
        "-m",
        str(prov),
        "-o",
        str(out_path),
    ]
    if password:
        cmd += ["-p", password]
    if bundle_id:
        cmd += ["-b", bundle_id]
    cmd.append(str(ipa))

    try:
        returncode, stdout, stderr, timed_out = await _run_process(
            cmd, timeout=ZSign_TIMEOUT, cwd=config.BASE_DIR
        )
    except OSError as exc:
        result["error"] = f"cannot start zsign: {exc}"
        return result

    result["output"] = stdout + (f"\n{stderr}" if stderr else "")

    if timed_out:
        out_path.unlink(missing_ok=True)
        result["error"] = f"zsign timed out after {ZSign_TIMEOUT}s"
        return result

    if returncode != 0 or not out_path.is_file():
        out_path.unlink(missing_ok=True)
        tail = (stderr or stdout).strip()[-1500:]
        result["error"] = tail or f"zsign exited with code {returncode}"
        return result

    app_name_match = _APP_NAME_RE.search(stdout)
    bundle_match = _BUNDLE_ID_RE.search(stdout)
    bundle_from_stdout = ""
    if bundle_match:
        bundle_from_stdout = bundle_match.group(1).strip()
        if bundle_id and " -> " in bundle_from_stdout:
            bundle_from_stdout = bundle_from_stdout.split(" -> ", 1)[1].strip()

    info = await asyncio.to_thread(_read_ipa_info, out_path)
    result.update(
        ok=True,
        app_name=(app_name_match.group(1).strip() if app_name_match else info["name"]),
        bundle_id=(bundle_from_stdout or info["bundle_id"]),
        version=info["version"],
        signed_path=str(out_path),
    )
    return result


def _parse_checker_json(output: str) -> dict[str, Any] | None:
    for line in reversed(output.splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and ("status" in data or "expirationDate" in data):
            return data
    return None


async def check_cert(p12_path: str | Path, password: str = "") -> dict[str, Any]:
    """Check a p12 certificate via node tools/checker/index.js --json."""
    result: dict[str, Any] = {
        "ok": False,
        "name": "",
        "status": "",
        "expiration": "",
        "message": "",
    }

    p12 = Path(p12_path)
    if not p12.is_file():
        result["message"] = "cert_not_found"
        return result

    cmd = [
        "node",
        str(config.BASE_DIR / "tools" / "checker" / "index.js"),
        str(p12),
        password or "",
        "--json",
    ]
    try:
        returncode, stdout, stderr, timed_out = await _run_process(
            cmd, timeout=CHECK_CERT_TIMEOUT, cwd=config.BASE_DIR
        )
    except OSError as exc:
        result["message"] = "checker_failed"
        logger.error("cannot start certificate checker: %s", exc)
        return result

    output = stdout + ("\n" + stderr if stderr else "")

    if timed_out:
        result["message"] = "timeout"
        logger.error("certificate checker timed out on %s", p12)
        return result

    if "Password is likely incorrect" in output:
        result["message"] = "invalid_pass"
        return result

    data = _parse_checker_json(output)
    if data is not None:
        status = str(data.get("status") or "")
        result.update(
            name=str(data.get("name") or ""),
            status=status,
            expiration=str(data.get("expirationDate") or ""),
        )
        if status == "Signed":
            result["ok"] = True
            result["message"] = "ok"
        elif status == "Revoked":
            result["message"] = "cert_revoked"
        else:
            result["message"] = status.lower() or "unknown_error"
        return result

    logger.error(
        "Failed to check cert %s (rc=%s):\n%s", p12, returncode, output.strip()
    )
    result["message"] = "unknown_error"
    return result
