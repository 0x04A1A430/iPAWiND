"""Standalone certificate check: .p12 (+ optional password) -> status card."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from bot import config, services, strings, ui
from bot.states import CheckCert

log = logging.getLogger(__name__)

router = Router(name="check")


def _menu_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup([ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")])


def _header(uid: int, step: int, body_key: str) -> str:
    return (
        f"<b>{ui.emoji('test', '🧪')} {ui.h(strings.get('check_title', uid))}</b>"
        f" · {ui.h(strings.get('check_step', uid, n=step))}\n"
        f"<blockquote>{strings.get(body_key, uid)}</blockquote>"
    )


def _cancel_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup([ui.btn(strings.get("btn_cancel", uid), "menu:main", icon="cross")])


def _password_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup(
        [
            ui.btn(strings.get("btn_skip", uid), "cert:checkskip"),
            ui.btn(strings.get("btn_cancel", uid), "menu:main", icon="cross"),
        ]
    )


def _result_text(uid: int, result: dict, password: str) -> str:
    ok = bool(result.get("ok"))
    icon = ui.emoji("check", "✅") if ok else ui.emoji("warning", "⚠️")
    title_key = "check_ok_title" if ok else "check_fail_title"
    name = str(result.get("name") or "").strip() or strings.get("check_empty", uid)
    status = strings.cert_status(result.get("status"), uid)
    expiration = str(result.get("expiration") or "").strip() or strings.get("check_empty", uid)
    message = str(result.get("message") or result.get("error") or "").strip()
    body = strings.get(
        "check_result_body",
        uid,
        name=ui.h(name),
        status=ui.h(status),
        expiration=ui.h(expiration),
        password=ui.h(password) if password else strings.get("check_empty", uid),
    )
    if not ok and message:
        body += strings.get("check_message_line", uid, message=ui.h(message[:300]))
    return (
        f"<b>{icon} {ui.h(strings.get(title_key, uid))}</b>\n"
        f"<blockquote>{body}</blockquote>"
    )


async def _run_check(bot, state: FSMContext, uid: int, panel, p12_path: str, password: str) -> None:
    panel = await ui.edit_panel(bot, panel, uid, _header(uid, 2, "check_running"), None)
    await ui.set_panel(state, panel)
    try:
        result = await services.check_cert(p12_path, password)
    except Exception as exc:
        log.exception("check_cert failed")
        result = {"ok": False, "message": str(exc)}
    if not isinstance(result, dict):
        result = {"ok": False, "message": strings.get("error_generic", uid, e_cross="")}
    text = _result_text(uid, result, password)
    # Drop the downloaded temp file; the panel ref stays valid after the reset.
    await ui.reset_state(state)
    await ui.edit_panel(bot, panel, uid, text, _menu_kb(uid))


# --------------------------------------------------------------------------- #
# Callbacks
# --------------------------------------------------------------------------- #


@router.callback_query(F.data == "cert:check", StateFilter("*"))
async def cb_check(call: CallbackQuery, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = call.from_user.id
    await state.set_state(CheckCert.p12)
    panel = await ui.show_callback(call, _header(uid, 1, "check_p12_ask"), _cancel_kb(uid))
    await ui.set_panel(state, panel)


@router.callback_query(F.data == "cert:checkskip", StateFilter(CheckCert.password))
async def cb_check_skip(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    data = await state.get_data()
    p12_path = data.get("check_p12")
    if not p12_path:
        await ui.reset_state(state)
        await ui.show_callback(call, strings.get("flow_expired", uid), _menu_kb(uid))
        return
    panel = await ui.show_callback(call, _header(uid, 2, "check_running"), None)
    await ui.set_panel(state, panel)
    await _run_check(call.bot, state, uid, panel, str(p12_path), "")


# --------------------------------------------------------------------------- #
# Message steps
# --------------------------------------------------------------------------- #


@router.message(StateFilter(CheckCert.p12), F.document)
async def on_check_p12(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    bot = message.bot
    doc = message.document
    filename = doc.file_name or ""
    panel = await ui.get_panel(state)
    if not filename.lower().endswith(".p12"):
        text = _header(uid, 1, "check_p12_ask") + "\n" + strings.get(
            "check_bad_p12", uid, e_cross=ui.emoji("cross", "❌")
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    uploads = Path(config.DATA_DIR) / "uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    dest = uploads / f"check_{uuid.uuid4().hex}.p12"
    await ui.track_pending(state, dest)
    panel = await ui.edit_panel(bot, panel, uid, _header(uid, 1, "check_downloading"), None)
    await ui.set_panel(state, panel)
    try:
        await services.download_document(bot, doc, str(dest))
    except Exception as exc:
        log.exception("check p12 download failed")
        text = _header(uid, 1, "check_p12_ask") + "\n" + strings.get(
            "download_failed",
            uid,
            e_cross=ui.emoji("cross", "❌"),
            error=ui.h(str(exc).strip()[:300] or exc.__class__.__name__),
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    await state.update_data(check_p12=str(dest))
    await state.set_state(CheckCert.password)
    panel = await ui.edit_panel(bot, panel, uid, _header(uid, 2, "check_password_ask"), _password_kb(uid))
    await ui.set_panel(state, panel)


@router.message(StateFilter(CheckCert.p12))
async def on_check_p12_text(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    text = _header(uid, 1, "check_p12_ask") + "\n" + strings.get(
        "check_bad_p12", uid, e_cross=ui.emoji("cross", "❌")
    )
    panel = await ui.edit_panel(message.bot, panel, uid, text, _cancel_kb(uid))
    await ui.set_panel(state, panel)


@router.message(StateFilter(CheckCert.password), F.text)
async def on_check_password(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    data = await state.get_data()
    p12_path = data.get("check_p12")
    panel = data.get("panel")
    if not p12_path:
        await ui.reset_state(state)
        await message.answer(strings.get("flow_expired", uid), reply_markup=_menu_kb(uid))
        return
    await _run_check(message.bot, state, uid, panel, str(p12_path), message.text or "")


@router.message(StateFilter(CheckCert.password))
async def on_check_password_non_text(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    panel = await ui.edit_panel(
        message.bot, panel, uid, _header(uid, 2, "check_password_ask"), _password_kb(uid)
    )
    await ui.set_panel(state, panel)


# --------------------------------------------------------------------------- #
# Fallback for stale callbacks (registered last in the router list)
# --------------------------------------------------------------------------- #


@router.callback_query(StateFilter("*"))
async def cb_stale(call: CallbackQuery) -> None:
    uid = call.from_user.id
    await ui.answer_callback(call, strings.get("flow_expired", uid))
