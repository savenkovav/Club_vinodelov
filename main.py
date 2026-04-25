import asyncio
import logging

from aiogram import Bot, Dispatcher

from bot.config import load_settings
from bot.handlers import build_root_router
from bot.database import build_session_factory


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = load_settings()

    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp["session_factory"] = build_session_factory(settings.database_url)
    dp["admin_ids"] = settings.admin_ids
    dp["manager_ids"] = settings.manager_ids or settings.admin_ids
    dp.include_router(build_root_router())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
