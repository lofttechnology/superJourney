from pathlib import Path

from app.domain.journey import load_riddles
from app.services.room_exploration import RoomExploration


def test_vasilyevsky_hidden_room_is_the_last_level():
    config = Path(__file__).parents[1] / "config/routes/vasilyevsky-island/levels.yaml"

    levels = load_riddles(config)

    assert levels[-1].title == "Скрытая комната"
    assert levels[-1].exploration is not None
    assert levels[-1].answer == "рассвет"


def _sample_room():
    return RoomExploration({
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
    })


def test_room_exploration_moves_and_inspects_items_with_typed_commands():
    room = _sample_room()

    assert "медная ручка" in room.handle("осмотреться")
    assert "три звезды" in room.handle("осмотреть ручка")
    assert "Тихий кабинет" in room.handle("идти на север")
    assert "РАССВЕТ" in room.handle("изучить карта")
    assert "нет" in room.handle("идти восток")
    assert room.handle("неизвестная команда") is None


def test_inline_keyboard_offers_visible_movement_and_item_actions():
    room = _sample_room()
    keyboard = room.inline_keyboard()
    buttons = [button for row in keyboard.inline_keyboard for button in row]

    assert [(button.text, button.callback_data) for button in buttons] == [
        ("⬆️ Север", "room:move:north"),
        ("🔎 медная ручка", "room:inspect:0"),
        ("👀 Осмотреться", "room:look"),
        ("❔ Помощь", "room:help"),
    ]

    assert "Тихий кабинет" in room.handle_action("move:north")
    assert "РАССВЕТ" in room.handle_action("inspect:0")
    assert "нет" in room.handle_action("move:east")
