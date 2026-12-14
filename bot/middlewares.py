"""Dispatcher middlewares."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import (
    Message,
    ReactionTypeCustomEmoji,
    ReactionTypeEmoji,
    TelegramObject,
)

log = logging.getLogger(__name__)

REACTION_CUSTOM_EMOJI_ID = "5825794181183836432"
REACTION_FALLBACK_EMOJI = "👀"
DELETE_DELAY_SECONDS = 4.0

# Custom-emoji reactions are rejected with REACTION_INVALID unless the bot
# owner has Telegram Premium (or a Fragment username). Probe once, then fall
# back to a regular emoji reaction.
_custom_reaction_supported: bool | None = None


class DeleteUserMessagesMiddleware(BaseMiddleware):
    """Clean up incoming non-command user messages.

    When a user sends a file or writes a non-command message, the bot reacts
    with a custom emoji (or eyes emoji fallback) and removes the message a few
    seconds later. Commands (text starting with "/") are kept so the chat
    history stays usable. In groups the bot may lack permission to react or
    delete; those errors are ignored.
    """

    def __init__(self) -> None:
        self._tasks: set[asyncio.Task[None]] = set()

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message):
            raw_text = event.text or event.caption or ""
            if not raw_text.lstrip().startswith("/"):
                bot = data.get("bot")
                if bot is not None:
                    task = asyncio.create_task(
                        self._react_and_delete(
                            bot=bot,
                            chat_id=event.chat.id,
                            message_id=event.message_id,
                        )
                    )
                    self._tasks.add(task)
                    task.add_done_callback(self._tasks.discard)

        return await handler(event, data)

    @staticmethod
    async def _set_reaction(bot: Any, chat_id: int, message_id: int) -> None:
        global _custom_reaction_supported
        if _custom_reaction_supported is not False:
            try:
                await bot.set_message_reaction(
                    chat_id=chat_id,
                    message_id=message_id,
                    reaction=[
                        ReactionTypeCustomEmoji(custom_emoji_id=REACTION_CUSTOM_EMOJI_ID)
                    ],
                )
                _custom_reaction_supported = True
                return
            except Exception as exc:  # noqa: BLE001 - reaction is best-effort
                _custom_reaction_supported = False
                log.info("Custom emoji reaction unavailable (%s); using fallback emoji", exc)
        try:
            await bot.set_message_reaction(
                chat_id=chat_id,
                message_id=message_id,
                reaction=[ReactionTypeEmoji(emoji=REACTION_FALLBACK_EMOJI)],
            )
        except Exception as exc:  # noqa: BLE001 - reaction is best-effort
            log.debug("Could not react to message %s: %s", message_id, exc)

    @classmethod
    async def _react_and_delete(cls, bot: Any, chat_id: int, message_id: int) -> None:
        await cls._set_reaction(bot, chat_id, message_id)

        await asyncio.sleep(DELETE_DELAY_SECONDS)

        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception as exc:  # noqa: BLE001 - deletion is best-effort
            log.debug("Could not delete message %s: %s", message_id, exc)
