from pathlib import Path

from app.domain.journey import load_riddles
from app.services.room_exploration import RoomExploration


def test_vasilyevsky_hidden_room_is_the_last_level():
    config = Path(__file__).parents[1] / "config/routes/vasilyevsky-island/levels.yaml"

    levels = load_riddles(config)

    assert levels[-1].title == "Скрытая комната"
    assert levels[-1].exploration is not None
    assert levels[-1].answer == "рассвет"


def test_room_exploration_moves_and_inspects_items():
    config = {
        "start_area": "entry",
        "commands": ["осмотреться", "осмотреть <предмет>", "идти <направление>", "помощь"],
        "areas": [
            {
                "id": "entry",
                "description": "Вход в комнату.",
                "exits": {"north": "study"},
                "items": [
                    {"name": "медная ручка", "aliases": ["ручка"], "description": "На ней три звезды."}
                ],
            },
            {
                "id": "study",
                "description": "Тихий кабинет.",
                "exits": {"south": "entry"},
                "items": [
                    {"name": "старая карта", "aliases": ["карта"], "description": "На обороте написано РАССВЕТ."}
                ],
            },
        ],
    }
    room = RoomExploration(config)

    assert "медная ручка" in room.handle("осмотреться")
    assert "три звезды" in room.handle("осмотреть ручка")
    assert "Тихий кабинет" in room.handle("идти на север")
    assert "РАССВЕТ" in room.handle("изучить карту")
    assert "нет" in room.handle("идти восток")
    assert room.handle("неизвестная команда") is None
