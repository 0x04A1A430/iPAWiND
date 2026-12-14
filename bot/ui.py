"""Telegram UI helpers for aiogram 3 (Bot API 10.5).

In-place panel edits, ephemeral panels in groups, styled inline buttons,
custom emoji (<tg-emoji>) and FSM-tracked status messages.
"""

from __future__ import annotations

import html
import logging
import shutil
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    EphemeralMessageParameters,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
    WebAppInfo,
)

from bot import config

log = logging.getLogger(__name__)

ICONS: dict[str, str] = {
    "memo": "5886330010054168711",
    "plus": "5877219383691972108",
    "folder": "5875206779196935950",
    "gear": "5877260593903177342",
    "trash": "5879896690210639947",
    "back": "5875082500023258804",
    "download": "5877307202888273539",
    "pencil": "5879841310902324730",
    "check": "5776375003280838798",
    "cross": "5778527486270770928",
    "lock": "5832546462478635761",
    "key": "6005570495603282482",
    "package": "5924720918826848520",
    "tag": "5854776233950188167",
    "pin": "5908961403917570106",
    "id": "5936017305585586269",
    "chart": "5877485980901971030",
    "user": "5771887475421090729",
    "save": "5884448719889240368",
    "globe": "5879585266426973039",
    "warning": "5881702736843511327",
    "shield": "5926783847453692661",
    "bolt": "5843553939672274145",
    "doc": "5839323457015256759",
    "new": "5886306834410640699",
    "phone": "5985833664884250583",
    "info": "5879785854284599288",
    "chat": "5886666250158870040",
    "upload": "5877540355187937244",
    "test": "5897607722295103204",
    "copy": "5875462364110787088",
    "bell": "5909201569898827582",
    "scissors": "5996812868308177363",
}

STYLE_PRIMARY = "primary"
STYLE_SUCCESS = "success"
STYLE_DANGER = "danger"

_NO_PREVIEW = LinkPreviewOptions(is_disabled=True)
_FALLBACK_EMOJI = "🔹"


# --------------------------------------------------------------------------- #
# Text / markup builders
# --------------------------------------------------------------------------- #


def h(text: Any) -> str:
    """Escape untrusted text for Telegram HTML parse mode."""
    return html.escape("" if text is None else str(text), quote=False)


def emoji(name: str, fallback: str = "") -> str:
    """Plain escaped emoji for message text.

    Telegram only accepts ``<tg-emoji>`` entities when the bot owner has
    Telegram Premium or a Fragment username; otherwise the Bot API rejects the
    whole message with ENTITY_TEXT_INVALID. Button icons (ICONS) are unaffected.
    """
    return h(fallback or _FALLBACK_EMOJI)


def btn(
    text: str,
    callback_data: str | None = None,
    url: str | None = None,
    style: str | None = None,
    icon: str | None = None,
    web_app: str | None = None,
) -> InlineKeyboardButton:
    """Inline button with optional style (primary/success/danger) and icon.

    Pass `web_app` to open the URL in Telegram's built-in web app browser.
    """
    icon_id: str | None = None
    if icon:
        icon_id = ICONS.get(icon)
        if icon_id is None and icon.isdigit():
            icon_id = icon
    return InlineKeyboardButton(
        text=text,
        callback_data=callback_data,
        url=url,
        web_app=WebAppInfo(url=web_app) if web_app else None,
        style=style,
        icon_custom_emoji_id=icon_id,
    )


def markup(*rows: Sequence[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(row) for row in rows if row])


# --------------------------------------------------------------------------- #
# Telegram calls
# --------------------------------------------------------------------------- #


def _not_modified(exc: TelegramBadRequest) -> bool:
    return "message is not modified" in str(exc).lower()


def _ephemeral_id(message: Any) -> int | None:
    value = getattr(message, "ephemeral_message_id", None)
    return int(value) if value is not None else None


async def answer_callback(call: CallbackQuery, toast: str | None = None) -> None:
    """Always answer a callback query; ignore "too old" errors."""
    try:
        if toast:
            await call.answer(toast[:200])
        else:
            await call.answer()
    except TelegramBadRequest as exc:
        log.debug("answerCallbackQuery failed: %s", exc)


async def _edit_regular(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None,
) -> bool:
    try:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            link_preview_options=_NO_PREVIEW,
        )
        return True
    except TelegramBadRequest as exc:
        if _not_modified(exc):
            return True
        log.debug("editMessageText failed: %s", exc)
        return False


async def _edit_ephemeral(
    bot: Bot,
    chat_id: int,
    user_id: int,
    ephemeral_message_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None,
) -> bool:
    try:
        await bot.edit_ephemeral_message_text(
            chat_id=chat_id,
            receiver_user_id=user_id,
            ephemeral_message_id=ephemeral_message_id,
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            link_preview_options=_NO_PREVIEW,
        )
        return True
    except TelegramBadRequest as exc:
        if _not_modified(exc):
            return True
        log.debug("editEphemeralMessageText failed: %s", exc)
        return False


async def _send_regular(
    bot: Bot,
    chat_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None,
) -> Message | None:
    try:
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            link_preview_options=_NO_PREVIEW,
        )
    except TelegramBadRequest as exc:
        log.warning("sendMessage failed: %s", exc)
        return None


async def show_callback(
    call: CallbackQuery,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    toast: str | None = None,
) -> dict[str, Any] | None:
    """Answer the callback and show `text` as the user's panel, in place where possible.

    Private chat: edit the callback message, fall back to a new message.
    Groups: edit the ephemeral message, otherwise send an ephemeral reply that
    replaces the callback message, otherwise edit the regular message, otherwise
    send a regular one. Returns a panel reference for later in-place edits.
    """
    bot = call.bot
    uid = call.from_user.id
    msg = call.message
    await answer_callback(call, toast)

    if msg is None:
        try:
            sent = await bot.send_message(
                chat_id=uid,
                text=text,
                parse_mode="HTML",
                reply_markup=reply_markup,
                link_preview_options=_NO_PREVIEW,
                ephemeral_message_parameters=EphemeralMessageParameters(
                    callback_query_id=call.id,
                    replace_callback_query_message=True,
                ),
            )
            return panel_ref(sent)
        except TelegramBadRequest as exc:
            log.debug("ephemeral reply without message failed: %s", exc)
        sent = await _send_regular(bot, uid, text, reply_markup)
        return panel_ref(sent) if sent else None

    ephemeral_id = _ephemeral_id(msg)
    if ephemeral_id:
        if await _edit_ephemeral(bot, msg.chat.id, uid, ephemeral_id, text, reply_markup):
            return panel_ref(msg)

    if msg.chat.type == "private":
        if isinstance(msg, Message) and await _edit_regular(
            bot, msg.chat.id, msg.message_id, text, reply_markup
        ):
            return panel_ref(msg)
        sent = await _send_regular(bot, msg.chat.id, text, reply_markup)
        return panel_ref(sent) if sent else None

    # Groups / supergroups: never post regular messages unless ephemeral fails.
    replace = not ephemeral_id
    try:
        sent = await bot.send_message(
            chat_id=msg.chat.id,
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            link_preview_options=_NO_PREVIEW,
            ephemeral_message_parameters=EphemeralMessageParameters(
                callback_query_id=call.id,
                replace_callback_query_message=replace,
            ),
        )
        return panel_ref(sent)
    except TelegramBadRequest as exc:
        log.debug("ephemeral group reply failed: %s", exc)

    if isinstance(msg, Message) and await _edit_regular(
        bot, msg.chat.id, msg.message_id, text, reply_markup
    ):
        return panel_ref(msg)
    sent = await _send_regular(bot, msg.chat.id, text, reply_markup)
    return panel_ref(sent) if sent else None


# --------------------------------------------------------------------------- #
# Panel tracking for message-driven flows (FSM data["panel"])
# --------------------------------------------------------------------------- #


def panel_ref(message: Any) -> dict[str, Any]:
    chat = getattr(message, "chat", None)
    return {
        "chat_id": int(getattr(chat, "id", 0) or 0),
        "chat_type": str(getattr(chat, "type", "private") or "private"),
        "message_id": getattr(message, "message_id", None),
        "ephemeral_message_id": _ephemeral_id(message),
    }


async def set_panel(state: FSMContext | None, panel: dict[str, Any] | None) -> None:
    if state is not None and panel:
        await state.update_data(panel=panel)


async def get_panel(state: FSMContext | None) -> dict[str, Any] | None:
    if state is None:
        return None
    data = await state.get_data()
    panel = data.get("panel")
    return panel if isinstance(panel, dict) else None


async def send_panel(
    bot: Bot,
    chat_id: int,
    user_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
    chat_type: str = "private",
) -> Message | None:
    """Send a new flow panel; in groups try to make it visible only to `user_id`."""
    if chat_type in {"group", "supergroup"}:
        try:
            return await bot.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode="HTML",
                reply_markup=reply_markup,
                link_preview_options=_NO_PREVIEW,
                ephemeral_message_parameters=EphemeralMessageParameters(
                    receiver_user_id=user_id
                ),
            )
        except TelegramBadRequest as exc:
            log.debug("ephemeral send failed: %s", exc)
    return await _send_regular(bot, chat_id, text, reply_markup)


async def edit_panel(
    bot: Bot,
    panel: dict[str, Any] | None,
    user_id: int,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> dict[str, Any] | None:
    """Edit the tracked panel; if it cannot be edited, send a fresh one.

    Returns the panel reference that now shows `text`.
    """
    if not panel:
        return None
    chat_id = int(panel.get("chat_id") or user_id)
    ephemeral_id = panel.get("ephemeral_message_id")
    if ephemeral_id:
        if await _edit_ephemeral(bot, chat_id, user_id, int(ephemeral_id), text, reply_markup):
            return panel
    elif panel.get("message_id"):
        if await _edit_regular(bot, chat_id, int(panel["message_id"]), text, reply_markup):
            return panel
    sent = await send_panel(
        bot,
        chat_id,
        user_id,
        text,
        reply_markup,
        str(panel.get("chat_type") or "private"),
    )
    return panel_ref(sent) if sent else panel


# --------------------------------------------------------------------------- #
# Pending files cleanup (FSM data["pending_files"])
# --------------------------------------------------------------------------- #


def _data_roots() -> tuple[Path, ...]:
    roots: list[Path] = []
    for value in (getattr(config, "DATA_DIR", None), getattr(config, "CERTS_DIR", None)):
        if not value:
            continue
        try:
            resolved = Path(value).resolve()
        except OSError:
            continue
        if resolved not in roots:
            roots.append(resolved)
    return tuple(roots)


def cleanup_paths(paths: Iterable[str | Path] | str | Path | None) -> None:
    """Remove files/dirs created by flows, but only strictly inside data dirs."""
    if paths is None:
        return
    if isinstance(paths, (str, Path)):
        paths = [paths]
    roots = _data_roots()
    for raw in paths:
        if not raw:
            continue
        try:
            target = Path(raw).resolve()
        except OSError as exc:
            log.debug("cannot resolve %s: %s", raw, exc)
            continue
        if not any(root in target.parents for root in roots):
            log.warning("refusing to delete path outside data dirs: %s", target)
            continue
        try:
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            else:
                target.unlink(missing_ok=True)
        except OSError as exc:
            log.debug("cleanup failed for %s: %s", raw, exc)


async def track_pending(state: FSMContext, *paths: str | Path) -> None:
    """Remember files/dirs to delete when the flow ends or is cancelled."""
    data = await state.get_data()
    files = [str(p) for p in (data.get("pending_files") or [])]
    for path in paths:
        value = str(path)
        if value not in files:
            files.append(value)
    await state.update_data(pending_files=files)


async def reset_state(state: FSMContext | None, *, keep: Iterable[str | Path] = ()) -> None:
    """Clear FSM state and delete pending files, except the ones in `keep`."""
    if state is None:
        return
    data = await state.get_data()
    keep_set: set[str] = set()
    for path in keep:
        try:
            keep_set.add(str(Path(path).resolve()))
        except OSError:
            keep_set.add(str(path))
    drop: list[str] = []
    for raw in data.get("pending_files") or []:
        try:
            if str(Path(raw).resolve()) in keep_set:
                continue
        except OSError:
            pass
        drop.append(str(raw))
    cleanup_paths(drop)
    await state.clear()
