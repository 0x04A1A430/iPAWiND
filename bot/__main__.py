"""Entry point: python -m bot."""

from __future__ import annotations

import asyncio
import logging
import sys
from typing import Any

from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import BotCommand

from bot.db import init_db
from bot.handlers import routers
from bot.loader import bot, dp
from bot.middlewares import DeleteUserMessagesMiddleware
from bot.storage import cleanup_loop, ensure_dirs

logger = logging.getLogger(__name__)
_cleanup_task: asyncio.Task | None = None

COMMANDS: list[BotCommand] = [
    BotCommand(command="start", description="Запуск бота"),
]


async def _on_startup(*args: Any, **kwargs: Any) -> None:
    global _cleanup_task
    if _cleanup_task is None or _cleanup_task.done():
        _cleanup_task = asyncio.create_task(cleanup_loop())
    try:
        await bot.set_my_commands(COMMANDS)
    except TelegramBadRequest as exc:
        # Older Bot API servers reject is_ephemeral; retry with plain commands.
        logger.warning("set_my_commands with is_ephemeral rejected: %s", exc)
        plain = [
            BotCommand(command=c.command, description=c.description) for c in COMMANDS
        ]
        await bot.set_my_commands(plain)


def _register_routers() -> None:
    items = [routers] if isinstance(routers, Router) else routers
    for router in items:
        dp.include_router(router)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s.%(msecs)03d %(levelname)s %(name)s - %(funcName)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    ensure_dirs()
    init_db()
    dp.message.outer_middleware(DeleteUserMessagesMiddleware())
    _register_routers()
    dp.startup.register(_on_startup)
    asyncio.run(dp.start_polling(bot))


if __name__ == "__main__":
    main()
