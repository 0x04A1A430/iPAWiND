from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from bot import config

server = TelegramAPIServer.from_base(config.BOT_API_BASE_URL, is_local=True)
session = AiohttpSession(api=server)

bot = Bot(
    token=config.BOT_TOKEN,
    session=session,
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML,
        link_preview_is_disabled=True,
    ),
)

dp = Dispatcher(storage=MemoryStorage())
