"""IPA signing flow: pick cert -> options (bundle id) -> send .ipa -> status card."""

from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
import uuid
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
)

from bot import config, db, services, storage, strings, ui
from bot.states import SignFlow

log = logging.getLogger(__name__)

router = Router(name="sign")

BUNDLE_ID_RE = re.compile(r"[A-Za-z0-9_.-]+")
MAX_BUNDLE_ID_LEN = 155


class _FlowError(Exception):
    """Signing/publishing failure with a user-facing message."""


def _menu_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup([ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")])


def _size_label(num_bytes: int | float) -> str:
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def _cross(uid: int, key: str, **kwargs) -> str:
    return strings.get(key, uid, e_cross=ui.emoji("cross", "❌"), **kwargs)


def _render_pick(uid: int) -> tuple[str, InlineKeyboardMarkup]:
    certs = db.list_certs(uid)
    title = f"<b>{ui.emoji('memo', '✍️')} {ui.h(strings.get('sign_title', uid))}</b>"
    rows: list[list[InlineKeyboardButton]] = []
    if not certs:
        body = strings.get("sign_no_certs", uid)
        rows.append(
            [
                ui.btn(
                    strings.get("btn_add_cert", uid),
                    "cert:add",
                    style=ui.STYLE_SUCCESS,
                    icon="new",
                )
            ]
        )
    else:
        body = strings.get("sign_pick_title", uid)
        for cert in certs:
            cert_id = str(cert.get("cert_id") or "")
            name = str(cert.get("name") or strings.get("cert_unnamed", uid))[:28]
            rows.append([ui.btn(name, f"sign:pick:{cert_id}", icon="key")])
        rows.append(
            [
                ui.btn(
                    strings.get("btn_add_cert", uid),
                    "cert:add",
                    style=ui.STYLE_SUCCESS,
                    icon="new",
                )
            ]
        )
    rows.append([ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")])
    return f"{title}\n<blockquote>{ui.h(body)}</blockquote>", ui.markup(*rows)


def _bundle_mode(uid: int, data: dict) -> str:
    if data.get("random_bundle"):
        return strings.get("bundle_random", uid)
    custom = data.get("custom_bundle_id")
    if custom:
        return strings.get("bundle_custom", uid, bundle_id=ui.h(custom))
    return strings.get("bundle_default", uid)


def _render_options(uid: int, cert: dict, data: dict) -> tuple[str, InlineKeyboardMarkup]:
    cert_name = str(cert.get("name") or strings.get("cert_unnamed", uid))
    body = strings.get(
        "sign_options_body",
        uid,
        cert_name=ui.h(cert_name),
        bundle_mode=_bundle_mode(uid, data),
    )
    text = (
        f"<b>{ui.emoji('memo', '✍️')} {ui.h(strings.get('sign_options_title', uid))}</b>\n"
        f"<blockquote>{body}</blockquote>"
    )
    kb = ui.markup(
        [ui.btn(strings.get("btn_sign_ipa", uid), "sign:go", style=ui.STYLE_PRIMARY, icon="memo")],
        [ui.btn(strings.get("btn_change_bundle", uid), "sign:bundle", icon="pencil")],
        [ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")],
    )
    return text, kb


def _bundle_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup(
        [ui.btn(strings.get("btn_random", uid), "sign:randombundle", icon="new")],
        [
            ui.btn(strings.get("btn_back", uid), "sign:options", icon="back"),
            ui.btn(strings.get("btn_menu", uid), "menu:main"),
        ],
    )


def _bundle_ask_text(uid: int, error: str | None = None) -> str:
    text = (
        f"<b>{ui.emoji('pencil', '✏️')} {ui.h(strings.get('btn_change_bundle', uid))}</b>\n"
        f"<blockquote>{strings.get('sign_bundle_ask', uid)}</blockquote>"
    )
    if error:
        text += "\n" + error
    return text


def _ipa_ask_text(uid: int, error: str | None = None) -> str:
    text = (
        f"<b>{ui.emoji('memo', '✍️')} {ui.h(strings.get('sign_title', uid))}</b>\n"
        f"<blockquote>{strings.get('sign_ipa_ask', uid)}</blockquote>"
    )
    if error:
        text += "\n" + error
    return text


def _ipa_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup(
        [
            ui.btn(strings.get("btn_back", uid), "sign:options", icon="back"),
            ui.btn(strings.get("btn_menu", uid), "menu:main"),
        ]
    )


def _status_text(uid: int, key: str) -> str:
    return (
        f"<b>{ui.emoji('bolt', '⚡')} {ui.h(strings.get('sign_title', uid))}</b>\n"
        f"<blockquote>{ui.h(strings.get(key, uid))}</blockquote>"
    )


def _done_card(
    uid: int,
    app_name: str,
    bundle_id: str,
    version: str,
    install_url: str,
    use_web_app: bool = True,
) -> tuple[str, InlineKeyboardMarkup]:
    body = strings.get(
        "sign_done_body",
        uid,
        app_name=ui.h(app_name),
        bundle_id=ui.h(bundle_id),
        version=ui.h(version),
        e_check=ui.emoji("check", "✅"),
    )
    text = (
        f"<b>{ui.emoji('check', '✅')} {ui.h(strings.get('sign_done_title', uid))}</b>\n"
        f"<blockquote>{body}</blockquote>"
    )
    install_btn = ui.btn(
        strings.get("btn_install", uid),
        web_app=install_url if use_web_app else None,
        url=None if use_web_app else install_url,
        style=ui.STYLE_SUCCESS,
        icon="download",
    )
    kb = ui.markup(
        [install_btn],
        [ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")],
    )
    return text, kb


def _fail_card(uid: int, title_key: str, error: str) -> tuple[str, InlineKeyboardMarkup]:
    body = strings.get(
        "sign_failed_body", uid, e_cross=ui.emoji("cross", "❌"), error=ui.h(error)
    )
    text = (
        f"<b>{ui.emoji('warning', '⚠️')} {ui.h(strings.get(title_key, uid))}</b>\n"
        f"<blockquote>{body}</blockquote>"
    )
    kb = ui.markup(
        [ui.btn(strings.get("btn_back", uid), "sign:list", icon="back")],
        [ui.btn(strings.get("btn_menu", uid), "menu:main")],
    )
    return text, kb


def _resolve_bundle_id(data: dict) -> str | None:
    if data.get("random_bundle"):
        return f"com.ipawind.{uuid.uuid4().hex[:10]}"
    custom = data.get("custom_bundle_id")
    if custom:
        return str(custom)
    return None


def _error_from_result(result: object) -> str:
    if isinstance(result, dict):
        error = str(result.get("error") or "").strip()
        if error:
            return error[:500]
        output = str(result.get("output") or "").strip()
        if output:
            return output[-400:]
    return "unknown error"


# --------------------------------------------------------------------------- #
# Callbacks
# --------------------------------------------------------------------------- #


@router.callback_query(F.data == "sign:list", StateFilter("*"))
async def cb_sign_list(call: CallbackQuery, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = call.from_user.id
    text, kb = _render_pick(uid)
    await ui.show_callback(call, text, kb)


@router.callback_query(F.data.startswith("sign:pick:"), StateFilter("*"))
async def cb_sign_pick(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    cert_id = (call.data or "").split(":", 2)[2]
    cert = db.get_cert(uid, cert_id)
    if not cert:
        text, kb = _render_pick(uid)
        await ui.show_callback(call, text, kb, toast=strings.get("certs_not_found", uid))
        return
    await ui.reset_state(state)
    await state.set_state(SignFlow.options)
    await state.update_data(cert_id=cert_id, custom_bundle_id=None, random_bundle=False)
    text, kb = _render_options(uid, cert, {})
    panel = await ui.show_callback(call, text, kb)
    await ui.set_panel(state, panel)


@router.callback_query(F.data == "sign:options", StateFilter("*"))
async def cb_sign_options(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    data = await state.get_data()
    cert_id = data.get("cert_id")
    cert = db.get_cert(uid, str(cert_id)) if cert_id else None
    if not cert:
        await ui.reset_state(state)
        text, kb = _render_pick(uid)
        await ui.show_callback(call, text, kb, toast=strings.get("flow_expired", uid))
        return
    await state.set_state(SignFlow.options)
    text, kb = _render_options(uid, cert, data)
    panel = await ui.show_callback(call, text, kb)
    await ui.set_panel(state, panel)


@router.callback_query(F.data == "sign:bundle", StateFilter(SignFlow.options))
async def cb_sign_bundle(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    await state.set_state(SignFlow.bundleid)
    panel = await ui.show_callback(call, _bundle_ask_text(uid), _bundle_kb(uid))
    await ui.set_panel(state, panel)


@router.callback_query(F.data == "sign:randombundle", StateFilter(SignFlow.bundleid))
async def cb_sign_random_bundle(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    await state.update_data(random_bundle=True, custom_bundle_id=None)
    data = await state.get_data()
    cert = db.get_cert(uid, str(data.get("cert_id") or ""))
    if not cert:
        await ui.reset_state(state)
        text, kb = _render_pick(uid)
        await ui.show_callback(call, text, kb, toast=strings.get("flow_expired", uid))
        return
    await state.set_state(SignFlow.options)
    text, kb = _render_options(uid, cert, data)
    panel = await ui.show_callback(
        call, text, kb, toast=strings.get("sign_bundle_random_set", uid)
    )
    await ui.set_panel(state, panel)


@router.callback_query(F.data == "sign:go", StateFilter(SignFlow.options))
async def cb_sign_go(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    data = await state.get_data()
    cert = db.get_cert(uid, str(data.get("cert_id") or ""))
    if not cert:
        await ui.reset_state(state)
        text, kb = _render_pick(uid)
        await ui.show_callback(call, text, kb, toast=strings.get("flow_expired", uid))
        return
    await state.set_state(SignFlow.ipa)
    panel = await ui.show_callback(call, _ipa_ask_text(uid), _ipa_kb(uid))
    await ui.set_panel(state, panel)


@router.message(Command("sign"), StateFilter("*"))
async def cmd_sign(message: Message, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = message.from_user.id
    text, kb = _render_pick(uid)
    chat = message.chat
    await ui.send_panel(message.bot, chat.id, uid, text, kb, chat.type)


# --------------------------------------------------------------------------- #
# Bundle ID text input
# --------------------------------------------------------------------------- #


@router.message(StateFilter(SignFlow.bundleid), F.text)
async def on_bundle_id(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    data = await state.get_data()
    panel = data.get("panel")
    cert = db.get_cert(uid, str(data.get("cert_id") or ""))
    if not cert:
        await ui.reset_state(state)
        await message.answer(strings.get("flow_expired", uid), reply_markup=_menu_kb(uid))
        return
    value = (message.text or "").strip()
    if not value or len(value) > MAX_BUNDLE_ID_LEN or not BUNDLE_ID_RE.fullmatch(value):
        error = _cross(uid, "sign_bundle_bad")
        panel = await ui.edit_panel(
            message.bot, panel, uid, _bundle_ask_text(uid, error), _bundle_kb(uid)
        )
        await ui.set_panel(state, panel)
        return
    await state.update_data(custom_bundle_id=value, random_bundle=False)
    await state.set_state(SignFlow.options)
    data = await state.get_data()
    text, kb = _render_options(uid, cert, data)
    panel = await ui.edit_panel(message.bot, panel, uid, text, kb)
    await ui.set_panel(state, panel)


@router.message(StateFilter(SignFlow.bundleid))
async def on_bundle_id_non_text(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    panel = await ui.edit_panel(
        message.bot, panel, uid, _bundle_ask_text(uid), _bundle_kb(uid)
    )
    await ui.set_panel(state, panel)


# --------------------------------------------------------------------------- #
# IPA upload + signing
# --------------------------------------------------------------------------- #

# 10 distinct signing statuses; each signing shows 3-4 random ones in sequence,
# each held for 3-5 seconds.
_DRAFT_STAGES: dict[str, list[str]] = {
    "ru": [
        "проверяем подпись ipa…",
        "распаковываем архив приложения…",
        "читаем сертификат разработчика…",
        "проверяем профиль provision…",
        "определяем bundle id…",
        "подписываем бинарник приложения…",
        "подписываем вложенные фреймворки…",
        "пересобираем архив ipa…",
        "проверяем целостность подписи…",
        "готовим установочную страницу…",
    ],
    "en": [
        "verifying ipa signature…",
        "unpacking application archive…",
        "reading developer certificate…",
        "checking provisioning profile…",
        "resolving bundle id…",
        "signing application binary…",
        "signing embedded frameworks…",
        "repackaging ipa archive…",
        "verifying signature integrity…",
        "preparing install page…",
    ],
}


def _pick_draft_schedule(uid: int) -> list[tuple[str, float]]:
    lang = (db.get_lang(uid) or "en").lower()
    stages = _DRAFT_STAGES.get(lang, _DRAFT_STAGES["en"])
    rng = secrets.SystemRandom()
    chosen = rng.sample(stages, rng.randint(3, 4))
    return [(status, rng.uniform(3.0, 5.0)) for status in chosen]


def _draft_text(uid: int, filename: str, percent: int, status: str) -> str:
    name = ui.h(filename[:64] or "app.ipa")
    return (
        f"<b>{ui.emoji('bolt', '⚡')} {ui.h(status)}</b>\n"
        f"<blockquote>{name}</blockquote>\n"
        f"<code>{percent}%</code>"
    )


async def _sign_with_draft(
    bot, uid: int, filename: str, coro, is_private: bool
):
    """Run signing and stream sendMessageDraft in private chats.

    Three or four random statuses from _DRAFT_STAGES are shown per signing,
    each held for 3-5 seconds; the total wait keeps the drafting visible even
    when zsign finishes almost instantly. Only the percentage is shown.
    """
    started = time.monotonic()
    task = asyncio.create_task(coro)
    if not is_private:
        return await task

    draft_id = secrets.randbelow(2**31 - 1) + 1
    schedule = _pick_draft_schedule(uid)
    total = max(0.1, sum(duration for _, duration in schedule))
    draft_ok = True
    try:
        while True:
            elapsed = time.monotonic() - started
            if task.done() and elapsed >= total:
                break
            if draft_ok:
                status = schedule[-1][0]
                acc = 0.0
                for stage, duration in schedule:
                    acc += duration
                    if elapsed < acc:
                        status = stage
                        break
                percent = min(100, int(elapsed / total * 100))
                try:
                    await bot.send_message_draft(
                        chat_id=uid,
                        draft_id=draft_id,
                        text=_draft_text(uid, filename, percent, status),
                        parse_mode="HTML",
                    )
                except Exception as exc:  # noqa: BLE001 - draft is best-effort
                    draft_ok = False
                    log.debug("sendMessageDraft failed: %s", exc)
            if task.done():
                remaining = total - (time.monotonic() - started)
                await asyncio.sleep(max(0.05, min(0.5, remaining)))
            else:
                await asyncio.sleep(0.7)
        return await task
    except asyncio.CancelledError:
        task.cancel()
        raise


async def _delete_panel(bot, panel: dict | None) -> None:
    if not panel or not panel.get("message_id"):
        return
    try:
        await bot.delete_message(
            chat_id=int(panel.get("chat_id") or 0),
            message_id=int(panel["message_id"]),
        )
    except Exception as exc:  # noqa: BLE001 - cleanup is best-effort
        log.debug("delete panel failed: %s", exc)


@router.message(StateFilter(SignFlow.ipa), F.document)
async def on_ipa_document(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    bot = message.bot
    doc = message.document
    filename = doc.file_name or ""
    data = await state.get_data()
    panel = data.get("panel")

    if not filename.lower().endswith(".ipa"):
        error = _cross(uid, "sign_bad_ipa")
        panel = await ui.edit_panel(bot, panel, uid, _ipa_ask_text(uid, error), _ipa_kb(uid))
        await ui.set_panel(state, panel)
        return

    limit = int(config.MAX_IPA_SIZE)
    if doc.file_size and doc.file_size > limit:
        error = _cross(
            uid,
            "sign_ipa_too_large",
            size=ui.h(_size_label(doc.file_size)),
            limit=ui.h(_size_label(limit)),
        )
        panel = await ui.edit_panel(bot, panel, uid, _ipa_ask_text(uid, error), _ipa_kb(uid))
        await ui.set_panel(state, panel)
        return

    cert = db.get_cert(uid, str(data.get("cert_id") or ""))
    if not cert:
        await ui.reset_state(state)
        await message.answer(strings.get("flow_expired", uid), reply_markup=_menu_kb(uid))
        return

    uploads = Path(config.DATA_DIR) / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    workdir = Path(config.DATA_DIR) / "work" / uuid.uuid4().hex
    workdir.mkdir(parents=True, exist_ok=True)
    ipa_path = uploads / f"{uuid.uuid4().hex}.ipa"
    await ui.track_pending(state, ipa_path, workdir)
    is_private = message.chat.type == "private"

    stage_key = "sign_download_failed_title"
    try:
        panel = await ui.edit_panel(bot, panel, uid, _status_text(uid, "sign_downloading"), None)
        await ui.set_panel(state, panel)
        await services.download_document(bot, doc, str(ipa_path))

        stage_key = "sign_failed_title"
        if is_private:
            # Private chats use sendMessageDraft for signing status; remove the
            # old panel message so no "signing…" message hangs in the chat.
            await _delete_panel(bot, panel)
            panel = None
        else:
            panel = await ui.edit_panel(bot, panel, uid, _status_text(uid, "sign_signing"), None)
            await ui.set_panel(state, panel)
        bundle_id = _resolve_bundle_id(data)
        result = await _sign_with_draft(
            bot,
            uid,
            filename,
            services.sign_ipa(
                cert.get("p12_path") or "",
                cert.get("prov_path") or "",
                cert.get("password") or "",
                str(ipa_path),
                bundle_id=bundle_id,
                workdir=str(workdir),
            ),
            is_private,
        )
        if not isinstance(result, dict) or not result.get("ok"):
            raise _FlowError(_error_from_result(result))

        stage_key = "sign_failed_title"
        if not is_private:
            panel = await ui.edit_panel(bot, panel, uid, _status_text(uid, "sign_publishing"), None)
            await ui.set_panel(state, panel)
        app_name = str(result.get("app_name") or Path(filename).stem or "App")
        signed_bundle = str(result.get("bundle_id") or bundle_id or "")
        version = str(result.get("version") or "1.0.0")
        signed_path = str(result.get("signed_path") or "")
        if not signed_path:
            raise _FlowError("signed file path is empty")
        published = await asyncio.to_thread(
            storage.publish_signed_ipa, signed_path, app_name, signed_bundle, version
        )
        install_url = str((published or {}).get("install_url") or "")
        if not install_url:
            raise _FlowError("publisher returned no install url")

        chat_type = str((panel or {}).get("chat_type") or message.chat.type or "private")
        text, kb = _done_card(
            uid,
            app_name,
            signed_bundle,
            version,
            install_url,
            use_web_app=(chat_type == "private"),
        )
        await ui.reset_state(state)
        if is_private:
            await bot.send_message(
                chat_id=uid,
                text=text,
                parse_mode="HTML",
                reply_markup=kb,
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
            await _delete_panel(bot, panel)
        else:
            await ui.edit_panel(bot, panel, uid, text, kb)
    except Exception as exc:
        log.exception("sign flow failed")
        error = str(exc).strip() or exc.__class__.__name__
        text, kb = _fail_card(uid, stage_key, error[:500])
        await ui.reset_state(state)
        if is_private:
            try:
                await bot.send_message(
                    chat_id=uid,
                    text=text,
                    parse_mode="HTML",
                    reply_markup=kb,
                    link_preview_options=LinkPreviewOptions(is_disabled=True),
                )
            except Exception as send_exc:  # noqa: BLE001 - best-effort card
                log.debug("send fail card failed: %s", send_exc)
            await _delete_panel(bot, panel)
        else:
            await ui.edit_panel(bot, panel, uid, text, kb)


@router.message(StateFilter(SignFlow.ipa))
async def on_ipa_non_document(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    error = _cross(uid, "sign_bad_ipa")
    panel = await ui.edit_panel(
        message.bot, panel, uid, _ipa_ask_text(uid, error), _ipa_kb(uid)
    )
    await ui.set_panel(state, panel)
