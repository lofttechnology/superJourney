"""Точка входа Telegram-бота superJourney."""

import asyncio
import logging
from os import getenv

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer

from app.config import get_settings
from app.domain.routes import load_routes
from app.handlers.route_selection import install_route_selection
from app.handlers.telegram_handlers import build_router
from app.infrastructure.database import UserProgressRepository

#test auto test

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


async def main() -> None:
    settings = get_settings()
    routes = load_routes(settings.levels_path.parent / "routes", settings.levels_path)
    repository = UserProgressRepository(settings.db_path)
    install_route_selection()
    journey = build_router(repository, routes)
    api_base_url = getenv("TELEGRAM_API_BASE_URL", "").strip()
    session = None
    if api_base_url:
        session = AiohttpSession(api=TelegramAPIServer.from_base(api_base_url))
    bot = Bot(token=settings.telegram_token, session=session)
    dispatcher = Dispatcher()
    dispatcher.include_router(journey.router)
    dispatcher.shutdown.register(journey.shutdown)

    logging.info("Starting superJourney with %s configured routes...", len(routes))
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


def run() -> None:
    asyncio.run(main())


if __name__ == "__main__":
    run()
