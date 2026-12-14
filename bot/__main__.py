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
from bot.storage import ensure_dirs

logger = logging.getLogger(__name__)

COMMANDS: list[BotCommand] = [
    BotCommand(command="start", description="Запуск бота"),
    BotCommand(command="cancel", description="Отменить текущее действие"),
    BotCommand(command="lang", description="Сменить язык"),
    BotCommand(command="sign", description="Подписать IPA", is_ephemeral=True),
]


async def _on_startup(*args: Any, **kwargs: Any) -> None:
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
