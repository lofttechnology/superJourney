from pathlib import Path

import pytest
from aiogram import Bot, Dispatcher
from aiogram_test_framework import TestClient

from app.domain.journey import Riddle
from app.infrastructure.database import UserProgressRepository
from app.handlers.telegram_handlers import build_router


@pytest.fixture
def levels() -> list[Riddle]:
    return [
        Riddle("Первое место", "Сколько будет два плюс два?", "4", "Первый уровень пройден!", "Точка 1", ("3", "4"), 30),
        Riddle("Второе место", "Столица Франции?", "Париж", "Второй уровень пройден!", "Точка 2", ("Лион", "Париж"), 30),
    ]


@pytest.fixture
def repository(tmp_path: Path) -> UserProgressRepository:
    return UserProgressRepository(tmp_path / "test.db")


@pytest.fixture
async def bot_client(repository: UserProgressRepository, levels: list[Riddle]):
    journey = build_router(repository, levels)

    def setup_dispatcher(bot: Bot, dispatcher: Dispatcher) -> None:
        dispatcher.include_router(journey.router)
        dispatcher.shutdown.register(journey.shutdown)

    client = await TestClient.create(
        bot_token="123456:TEST_TOKEN",
        bot_id=123456,
        bot_username="superjourney_test_bot",
        bot_first_name="superJourney test bot",
        setup_dispatcher_func=setup_dispatcher,
    )
    try:
        yield client
    finally:
        await client.close()


@pytest.fixture
def sample_levels_yaml() -> str:
    return """levels:
  - id: first
    title: Test location
    question: Test question?
    answer: correct
    options: [wrong]
"""
