"""Certificate management: add (.p12 + password + .mobileprovision), list, view, delete."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot import config, db, services, strings, ui
from bot.states import AddCert

log = logging.getLogger(__name__)

router = Router(name="cert")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def _certs_dir(uid: int) -> Path:
    path = Path(config.DATA_DIR) / "certs" / str(uid)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cancel_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup(
        [ui.btn(strings.get("btn_cancel", uid), "menu:main", icon="cross")]
    )


def _password_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup(
        [
            ui.btn(strings.get("btn_skip", uid), "cert:addskip"),
            ui.btn(strings.get("btn_cancel", uid), "menu:main", icon="cross"),
        ]
    )


def _step_text(uid: int, n: int, icon_name: str, fallback: str, body_key: str) -> str:
    return (
        f"<b>{ui.emoji(icon_name, fallback)} {ui.h(strings.get('add_title', uid))}</b>"
        f" Â· {ui.h(strings.get('add_step', uid, n=n))}\n"
        f"<blockquote>{strings.get(body_key, uid)}</blockquote>"
    )


def _expired_kb(uid: int) -> InlineKeyboardMarkup:
    return ui.markup([ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")])


def _err(exc: BaseException) -> str:
    return ui.h(str(exc).strip()[:300] or exc.__class__.__name__)


def _error_text(uid: int, key: str, error: str) -> str:
    return strings.get(
        key,
        uid,
        e_cross=ui.emoji("cross", "âŒ"),
        error=error,
    )


def _render_list(uid: int) -> tuple[str, InlineKeyboardMarkup]:
    certs = db.list_certs(uid)
    title = f"<b>{ui.emoji('folder', 'ðŸ“')} {ui.h(strings.get('certs_title', uid))}</b>"
    rows: list[list[InlineKeyboardButton]] = []
    if not certs:
        body = strings.get("certs_empty", uid)
    else:
        body = strings.get("certs_count", uid, count=len(certs))
        for cert in certs:
            cert_id = str(cert.get("cert_id") or "")
            name = str(cert.get("name") or strings.get("cert_unnamed", uid))[:28]
            rows.append(
                [
                    ui.btn(name, f"cert:view:{cert_id}", icon="doc"),
                    ui.btn(
                        strings.get("btn_delete", uid),
                        f"cert:del:{cert_id}",
                        style=ui.STYLE_DANGER,
                        icon="trash",
                    ),
                ]
            )
    rows.append(
        [
            ui.btn(strings.get("btn_add_cert", uid), "cert:add", style=ui.STYLE_SUCCESS, icon="new"),
            ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back"),
        ]
    )
    return f"{title}\n<blockquote>{ui.h(body)}</blockquote>", ui.markup(*rows)


# --------------------------------------------------------------------------- #
# Add certificate callbacks
# --------------------------------------------------------------------------- #


@router.callback_query(F.data == "cert:add", StateFilter("*"))
async def cb_add_cert(call: CallbackQuery, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = call.from_user.id
    await state.set_state(AddCert.p12)
    text = _step_text(uid, 1, "lock", "ðŸ”", "add_p12_ask")
    panel = await ui.show_callback(call, text, _cancel_kb(uid))
    await ui.set_panel(state, panel)


@router.callback_query(F.data == "cert:addskip", StateFilter(AddCert.password))
async def cb_add_skip(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    data = await state.get_data()
    p12_path = data.get("p12_path")
    if not p12_path:
        await ui.reset_state(state)
        await ui.show_callback(
            call,
            strings.get("flow_expired", uid),
            _expired_kb(uid),
        )
        return
    text = _step_text(uid, 2, "key", "ðŸ”‘", "add_password_ask")
    panel = await ui.show_callback(call, text, None)
    await ui.set_panel(state, panel)
    await _submit_password(call.bot, state, uid, panel, str(p12_path), "")


# --------------------------------------------------------------------------- #
# Add certificate: message steps
# --------------------------------------------------------------------------- #


async def _submit_password(bot, state: FSMContext, uid: int, panel, p12_path: str, password: str) -> None:
    """Validate the .p12 with the given password; on success move on to the profile step."""
    panel = await ui.edit_panel(
        bot, panel, uid, _step_text(uid, 2, "key", "ðŸ”‘", "add_checking"), None
    )
    await ui.set_panel(state, panel)
    try:
        result = await services.check_cert(p12_path, password)
    except Exception as exc:
        log.exception("check_cert failed")
        result = {"ok": False, "message": str(exc)}
    if not result or not result.get("ok"):
        message = str(
            (result or {}).get("message")
            or (result or {}).get("error")
            or strings.get("add_cert_invalid_default", uid)
        )
        text = _step_text(uid, 2, "key", "ðŸ”‘", "add_password_ask") + "\n" + strings.get(
            "add_cert_invalid",
            uid,
            e_cross=ui.emoji("cross", "âŒ"),
            message=ui.h(message[:300]),
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _password_kb(uid))
        await ui.set_panel(state, panel)
        return

    name = str(result.get("name") or "").strip()[:64] or Path(p12_path).stem[:64]
    await state.update_data(password=password, name=name)
    await state.set_state(AddCert.prov)
    text = _step_text(uid, 3, "doc", "ðŸ“„", "add_prov_ask")
    panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
    await ui.set_panel(state, panel)


@router.message(StateFilter(AddCert.p12), F.document)
async def on_p12_document(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    bot = message.bot
    doc = message.document
    filename = doc.file_name or ""
    panel = await ui.get_panel(state)
    if not filename.lower().endswith(".p12"):
        text = (
            _step_text(uid, 1, "lock", "ðŸ”", "add_p12_ask")
            + "\n"
            + strings.get("add_bad_p12", uid, e_cross=ui.emoji("cross", "âŒ"))
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    dest = _certs_dir(uid) / f"{uuid.uuid4().hex}.p12"
    await ui.track_pending(state, dest)
    text = _step_text(uid, 1, "lock", "ðŸ”", "add_downloading")
    panel = await ui.edit_panel(bot, panel, uid, text, None)
    await ui.set_panel(state, panel)
    try:
        await services.download_document(bot, doc, str(dest))
    except Exception as exc:
        log.exception("p12 download failed")
        text = _step_text(uid, 1, "lock", "ðŸ”", "add_p12_ask") + "\n" + _error_text(
            uid, "download_failed", _err(exc)
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    await state.update_data(p12_path=str(dest), p12_name=filename[:128])
    await state.set_state(AddCert.password)
    text = _step_text(uid, 2, "key", "ðŸ”‘", "add_password_ask")
    panel = await ui.edit_panel(bot, panel, uid, text, _password_kb(uid))
    await ui.set_panel(state, panel)


@router.message(StateFilter(AddCert.p12))
async def on_p12_text(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    text = (
        _step_text(uid, 1, "lock", "ðŸ”", "add_p12_ask")
        + "\n"
        + strings.get("add_bad_p12", uid, e_cross=ui.emoji("cross", "âŒ"))
    )
    panel = await ui.edit_panel(message.bot, panel, uid, text, _cancel_kb(uid))
    await ui.set_panel(state, panel)


@router.message(StateFilter(AddCert.password), F.text)
async def on_password(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    data = await state.get_data()
    p12_path = data.get("p12_path")
    panel = data.get("panel")
    if not p12_path:
        await ui.reset_state(state)
        await message.answer(
            strings.get("flow_expired", uid), reply_markup=_expired_kb(uid)
        )
        return
    await _submit_password(
        message.bot, state, uid, panel, str(p12_path), message.text or ""
    )


@router.message(StateFilter(AddCert.password))
async def on_password_non_text(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    text = _step_text(uid, 2, "key", "ðŸ”‘", "add_password_ask")
    panel = await ui.edit_panel(message.bot, panel, uid, text, _password_kb(uid))
    await ui.set_panel(state, panel)


@router.message(StateFilter(AddCert.prov), F.document)
async def on_prov_document(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    bot = message.bot
    doc = message.document
    filename = doc.file_name or ""
    data = await state.get_data()
    panel = data.get("panel")
    if not filename.lower().endswith(".mobileprovision"):
        text = (
            _step_text(uid, 3, "doc", "ðŸ“„", "add_prov_ask")
            + "\n"
            + strings.get("add_bad_prov", uid, e_cross=ui.emoji("cross", "âŒ"))
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    p12_path = data.get("p12_path")
    if not p12_path:
        await ui.reset_state(state)
        await message.answer(
            strings.get("flow_expired", uid), reply_markup=_expired_kb(uid)
        )
        return

    dest = _certs_dir(uid) / f"{uuid.uuid4().hex}.mobileprovision"
    await ui.track_pending(state, dest)
    text = _step_text(uid, 3, "doc", "ðŸ“„", "add_downloading_prov")
    panel = await ui.edit_panel(bot, panel, uid, text, None)
    await ui.set_panel(state, panel)
    try:
        await services.download_document(bot, doc, str(dest))
    except Exception as exc:
        log.exception("provision download failed")
        text = _step_text(uid, 3, "doc", "ðŸ“„", "add_prov_ask") + "\n" + _error_text(
            uid, "download_failed", _err(exc)
        )
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    cert_id = uuid.uuid4().hex[:12]
    password = str(data.get("password") or "")
    name = str(data.get("name") or Path(str(p12_path)).stem)[:64]
    try:
        db.add_cert(uid, str(p12_path), str(dest), password, name, cert_id)
    except Exception as exc:
        log.exception("add_cert failed")
        text = _error_text(uid, "add_failed", _err(exc))
        panel = await ui.edit_panel(bot, panel, uid, text, _cancel_kb(uid))
        await ui.set_panel(state, panel)
        return

    text = (
        f"<b>{ui.emoji('check', 'âœ…')} {ui.h(strings.get('add_done_title', uid))}</b>\n"
        f"<blockquote>{strings.get('add_done_body', uid, name=ui.h(name), cert_id=ui.h(cert_id))}</blockquote>"
    )
    kb = ui.markup(
        [ui.btn(strings.get("btn_my_certs", uid), "cert:list", icon="folder")],
        [ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")],
    )
    panel = await ui.edit_panel(bot, panel, uid, text, kb)
    await ui.reset_state(state, keep=(str(p12_path), str(dest)))


@router.message(StateFilter(AddCert.prov))
async def on_prov_non_document(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    panel = await ui.get_panel(state)
    text = (
        _step_text(uid, 3, "doc", "ðŸ“„", "add_prov_ask")
        + "\n"
        + strings.get("add_bad_prov", uid, e_cross=ui.emoji("cross", "âŒ"))
    )
    panel = await ui.edit_panel(message.bot, panel, uid, text, _cancel_kb(uid))
    await ui.set_panel(state, panel)


# --------------------------------------------------------------------------- #
# List / view / delete
# --------------------------------------------------------------------------- #


@router.callback_query(F.data == "cert:list", StateFilter("*"))
async def cb_list(call: CallbackQuery, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = call.from_user.id
    text, kb = _render_list(uid)
    await ui.show_callback(call, text, kb)


@router.callback_query(F.data.startswith("cert:view:"), StateFilter("*"))
async def cb_view(call: CallbackQuery) -> None:
    uid = call.from_user.id
    cert_id = (call.data or "").split(":", 2)[2]
    cert = db.get_cert(uid, cert_id)
    if not cert:
        text, kb = _render_list(uid)
        await ui.show_callback(call, text, kb, toast=strings.get("certs_not_found", uid))
        return
    state_key = "password_set" if cert.get("password") else "password_none"
    body = strings.get(
        "cert_view_body",
        uid,
        name=ui.h(cert.get("name") or strings.get("cert_unnamed", uid)),
        cert_id=ui.h(cert_id),
        password_state=ui.h(strings.get(state_key, uid)),
    )
    text = (
        f"<b>{ui.emoji('doc', 'ðŸ“„')} {ui.h(strings.get('cert_view_title', uid))}</b>\n"
        f"<blockquote>{body}</blockquote>"
    )
    kb = ui.markup(
        [
            ui.btn(strings.get("btn_my_certs", uid), "cert:list", icon="folder"),
            ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back"),
        ]
    )
    await ui.show_callback(call, text, kb)


@router.callback_query(F.data.startswith("cert:del:"), StateFilter("*"))
async def cb_delete(call: CallbackQuery) -> None:
    uid = call.from_user.id
    cert_id = (call.data or "").split(":", 2)[2]
    cert = db.get_cert(uid, cert_id)
    if cert is None:
        text, kb = _render_list(uid)
        await ui.show_callback(call, text, kb, toast=strings.get("certs_not_found", uid))
        return
    deleted = db.delete_cert(uid, cert_id)
    if deleted:
        ui.cleanup_paths([cert.get("p12_path"), cert.get("prov_path")])
        toast = strings.get("certs_deleted", uid)
    else:
        toast = strings.get("certs_delete_failed", uid)
    text, kb = _render_list(uid)
    await ui.show_callback(call, text, kb, toast=toast)
