"""Dispatcher middlewares."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

log = logging.getLogger(__name__)


class DeleteUserMessagesMiddleware(BaseMiddleware):
    """Delete incoming non-command user messages after the handler finishes.

    Commands (text starting with "/") are kept so the chat history stays usable;
    uploaded files, passwords and other input messages are cleaned up so the
    bot chat does not turn into a dump. In groups the bot may lack permission
    to delete messages; those errors are ignored.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        raw_text = event.text or event.caption or ""
        is_command = raw_text.lstrip().startswith("/")
        try:
            return await handler(event, data)
        finally:
            if not is_command:
                try:
                    await event.delete()
                except Exception as exc:  # noqa: BLE001 - deletion is best-effort
                    log.debug("Could not delete user message %s: %s", event.message_id, exc)
