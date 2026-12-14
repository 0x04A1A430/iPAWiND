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
REACTION_DEFAULT_EMOJI = "👀"
DELETE_DELAY_SECONDS = 4.0

# Custom emoji reactions are only accepted in chats where an admin explicitly
# allowed them (or when already present on the message); private bot chats
# don't support them. Probe once for non-private chats, fallback to eyes.
_custom_reaction_supported: bool | None = None


class DeleteUserMessagesMiddleware(BaseMiddleware):
    """React immediately to incoming non-command messages and delete them later.

    In private chats the bot reacts with the standard eyes emoji (custom emoji
    reactions are rejected by Telegram there). In groups it tries the custom
    emoji once and falls back to eyes if the chat doesn't allow it.
    Commands (text starting with "/") are kept.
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
                    # React before running the handler so the reaction is
                    # instant and never queued behind file download/signing.
                    await self._set_reaction(
                        bot=bot,
                        chat_id=event.chat.id,
                        message_id=event.message_id,
                        is_private=event.chat.type == "private",
                    )
                    task = asyncio.create_task(
                        self._delete_later(
                            bot=bot,
                            chat_id=event.chat.id,
                            message_id=event.message_id,
                        )
                    )
                    self._tasks.add(task)
                    task.add_done_callback(self._tasks.discard)

        return await handler(event, data)

    @staticmethod
    async def _set_reaction(
        bot: Any, chat_id: int, message_id: int, is_private: bool
    ) -> None:
        global _custom_reaction_supported
        if is_private:
            try:
                await bot.set_message_reaction(
                    chat_id=chat_id,
                    message_id=message_id,
                    reaction=[ReactionTypeEmoji(emoji=REACTION_DEFAULT_EMOJI)],
                )
            except Exception as exc:  # noqa: BLE001 - reaction is best-effort
                log.debug("Could not react to message %s: %s", message_id, exc)
            return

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
                reaction=[ReactionTypeEmoji(emoji=REACTION_DEFAULT_EMOJI)],
            )
        except Exception as exc:  # noqa: BLE001 - reaction is best-effort
            log.debug("Could not react to message %s: %s", message_id, exc)

    @staticmethod
    async def _delete_later(bot: Any, chat_id: int, message_id: int) -> None:
        await asyncio.sleep(DELETE_DELAY_SECONDS)
        try:
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception as exc:  # noqa: BLE001 - deletion is best-effort
            log.debug("Could not delete message %s: %s", message_id, exc)
