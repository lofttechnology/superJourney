"""Точка входа Telegram-бота superJourney.

Модуль загружает конфигурацию и уровни, настраивает хранилище и запускает
асинхронный опрос обновлений Telegram.
"""

import asyncio
import logging
from os import getenv

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer

from app.config import get_settings
from app.domain.journey import load_riddles
from app.handlers.telegram_handlers import build_router
from app.infrastructure.database import UserProgressRepository

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


async def main() -> None:
    """Инициализировать приложение и обслуживать обновления Telegram.

    Загружает настройки и уровни, подключает маршрутизатор путешествия,
    а при завершении опроса закрывает HTTP-сессию бота.
    """
    settings = get_settings()
    levels = load_riddles(settings.levels_path)
    repository = UserProgressRepository(settings.db_path)
    journey = build_router(repository, levels)
    api_base_url = getenv("TELEGRAM_API_BASE_URL", "").strip()
    session = None
    if api_base_url:
        session = AiohttpSession(api=TelegramAPIServer.from_base(api_base_url))
    bot = Bot(token=settings.telegram_token, session=session)
    dispatcher = Dispatcher()
    dispatcher.include_router(journey.router)
    dispatcher.shutdown.register(journey.shutdown)

    logging.info("Starting superJourney with Aiogram and %s configured levels...", len(levels))
    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


def run() -> None:
    """Запустить асинхронное приложение из синхронной точки входа."""
    asyncio.run(main())


if __name__ == "__main__":
    run()
