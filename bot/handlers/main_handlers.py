"""Main menu, language switch, help and /cancel."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from bot import db, strings, ui

log = logging.getLogger(__name__)

router = Router(name="main")

LANGS: tuple[tuple[str, str], ...] = (("en", "lang_en"), ("ru", "lang_ru"))


def main_text(uid: int) -> str:
    return (
        f"<b>{ui.emoji('bolt', '⚡')} {ui.h(strings.get('menu_title', uid))}</b>\n"
        f"<blockquote>{ui.h(strings.get('menu_subtitle', uid))}</blockquote>"
    )


def main_keyboard(uid: int) -> InlineKeyboardMarkup:
    return ui.markup(
        [
            ui.btn(strings.get("btn_sign", uid), "sign:list", style=ui.STYLE_PRIMARY, icon="memo"),
            ui.btn(strings.get("btn_add_cert", uid), "cert:add", style=ui.STYLE_SUCCESS, icon="plus"),
        ],
        [
            ui.btn(strings.get("btn_check_cert", uid), "cert:check", icon="test"),
            ui.btn(strings.get("btn_my_certs", uid), "cert:list", icon="folder"),
        ],
        [
            ui.btn(strings.get("btn_language", uid), "lang:menu", icon="globe"),
            ui.btn(strings.get("btn_info", uid), "menu:help", icon="info"),
        ],
    )


def help_text(uid: int) -> str:
    return (
        f"<b>{ui.emoji('info', 'ℹ️')} {ui.h(strings.get('help_title', uid))}</b>\n"
        f"<blockquote>{ui.h(strings.get('help_body', uid))}</blockquote>"
    )


def lang_text(uid: int) -> str:
    return f"<b>{ui.emoji('globe', '🌐')} {ui.h(strings.get('lang_title', uid))}</b>"


def lang_keyboard(uid: int) -> InlineKeyboardMarkup:
    current = db.get_lang(uid)
    rows = []
    for code, key in LANGS:
        style = ui.STYLE_PRIMARY if code == current else None
        rows.append([ui.btn(strings.get(key, uid), f"lang:set:{code}", style=style, icon="globe")])
    rows.append([ui.btn(strings.get("btn_back", uid), "menu:back", icon="back")])
    return ui.markup(*rows)


# --------------------------------------------------------------------------- #
# Commands
# --------------------------------------------------------------------------- #


@router.message(CommandStart(), StateFilter("*"))
@router.message(Command("menu"), StateFilter("*"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = message.from_user.id
    await message.answer(main_text(uid), reply_markup=main_keyboard(uid))


@router.message(Command("help"), StateFilter("*"))
async def cmd_help(message: Message, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = message.from_user.id
    await message.answer(
        help_text(uid),
        reply_markup=ui.markup([ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")]),
    )


@router.message(Command("lang"), StateFilter("*"))
async def cmd_lang(message: Message, state: FSMContext) -> None:
    uid = message.from_user.id
    await message.answer(lang_text(uid), reply_markup=lang_keyboard(uid))


@router.message(Command("cancel"), StateFilter("*"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = message.from_user.id
    await message.answer(main_text(uid), reply_markup=main_keyboard(uid))


# --------------------------------------------------------------------------- #
# Callbacks
# --------------------------------------------------------------------------- #


@router.callback_query(F.data.in_({"menu:main", "menu:back"}), StateFilter("*"))
async def cb_menu(call: CallbackQuery, state: FSMContext) -> None:
    await ui.reset_state(state)
    uid = call.from_user.id
    await ui.show_callback(call, main_text(uid), main_keyboard(uid))


@router.callback_query(F.data == "menu:help", StateFilter("*"))
async def cb_help(call: CallbackQuery) -> None:
    uid = call.from_user.id
    await ui.show_callback(
        call,
        help_text(uid),
        ui.markup([ui.btn(strings.get("btn_menu", uid), "menu:main", icon="back")]),
    )


@router.callback_query(F.data == "lang:menu", StateFilter("*"))
async def cb_lang_menu(call: CallbackQuery) -> None:
    uid = call.from_user.id
    await ui.show_callback(call, lang_text(uid), lang_keyboard(uid))


@router.callback_query(F.data.startswith("lang:set:"), StateFilter("*"))
async def cb_lang_set(call: CallbackQuery, state: FSMContext) -> None:
    uid = call.from_user.id
    code = (call.data or "").split(":", 2)[2]
    codes = {c for c, _ in LANGS}
    if code not in codes:
        await ui.show_callback(
            call, lang_text(uid), lang_keyboard(uid), toast=strings.get("lang_bad", uid)
        )
        return
    db.set_lang(uid, code)
    await ui.reset_state(state)
    await ui.show_callback(
        call,
        main_text(uid),
        main_keyboard(uid),
        toast=strings.get("lang_changed", uid),
    )
