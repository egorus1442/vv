"""Точка входа: сборка и запуск Telegram-бота."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import load_config
from db import Storage
from handlers import admin as admin_handlers
from handlers import common, user
from vkusvill_client import VkusvillClient


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    config = load_config()

    storage = Storage(config.db_path)
    await storage.init()

    vv_client = VkusvillClient(config.mcp_url)

    bot = Bot(token=config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    dp["config"] = config
    dp["storage"] = storage
    dp["vv_client"] = vv_client

    dp.include_router(admin_handlers.build_router(config.admin_id))
    dp.include_router(common.router)
    dp.include_router(user.router)

    await bot.delete_webhook(drop_pending_updates=True)

    logging.getLogger(__name__).info("Бот запущен, admin_id=%s", config.admin_id)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
