"""Adventurelib-backed exploration of a configured room."""

from adventurelib import Bag, Item, Pattern, Room
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


_DIRECTION_ALIASES = {
    "север": "north", "на север": "north", "north": "north",
    "юг": "south", "на юг": "south", "south": "south",
    "восток": "east", "на восток": "east", "east": "east",
    "запад": "west", "на запад": "west", "west": "west",
}
_DIRECTION_LABELS = {"north": "⬆️ Север", "south": "⬇️ Юг", "east": "➡️ Восток", "west": "⬅️ Запад"}


class RoomExploration:
    """A per-player world built from the exploration section of a level YAML."""

    def __init__(self, config: dict):
        self.config = config
        self.areas: dict[str, Room] = {}
        self.item_descriptions: dict[str, str] = {}
        self.current_area_id = config["start_area"]

        for area in config["areas"]:
            room = Room(area["description"])
            room.items = Bag()
            self.areas[area["id"]] = room
            for item_data in area.get("items", []):
                item = Item(item_data["name"], *item_data.get("aliases", []))
                room.items.add(item)
                self.item_descriptions[item.name.lower()] = item_data["description"]

        for area in config["areas"]:
            room = self.areas[area["id"]]
            for direction, destination in area.get("exits", {}).items():
                if direction not in {"north", "south", "east", "west"}:
                    raise ValueError(f"Unsupported room direction: {direction}")
                if getattr(room, direction) is None:
                    setattr(room, direction, self.areas[destination])

        # adventurelib's Pattern parser is used for typed commands; Telegram
        # callbacks call the same movement and inspection actions directly.
        self.patterns = (
            (Pattern("осмотреться"), self._look),
            (Pattern("look"), self._look),
            (Pattern("помощь"), self._help),
            (Pattern("help"), self._help),
            (Pattern("осмотреть ITEM"), self._inspect),
            (Pattern("изучить ITEM"), self._inspect),
            (Pattern("inspect ITEM"), self._inspect),
            (Pattern("идти DIRECTION"), self._move),
            (Pattern("перейти DIRECTION"), self._move),
            (Pattern("go DIRECTION"), self._move),
        )

    @property
    def current_room(self) -> Room:
        return self.areas[self.current_area_id]

    def handle(self, command: str) -> str | None:
        """Parse an adventurelib command; return None for an answer/non-command."""
        words = command.strip().lower().split()
        for pattern, handler in self.patterns:
            arguments = pattern.match(words)
            if arguments is not None:
                return handler(**arguments)
        return None

    def handle_action(self, action: str) -> str | None:
        """Run an allow-listed inline-button action."""
        parts = action.split(":")
        if len(parts) == 2 and parts[0] == "move":
            direction = parts[1]
            if direction in self.current_room.exits():
                return self._move(direction)
            return "В этом направлении прохода нет."
        if len(parts) == 2 and parts[0] == "inspect" and parts[1].isdigit():
            items = self._visible_items()
            index = int(parts[1])
            if 0 <= index < len(items):
                return self._inspect(items[index].name)
            return "Этот предмет больше не виден в текущей части комнаты."
        if action == "look":
            return self._look()
        if action == "help":
            return self._help()
        return None

    def inline_keyboard(self) -> InlineKeyboardMarkup:
        """Build movement and visible-item buttons for the current area."""
        rows = [
            [InlineKeyboardButton(text=_DIRECTION_LABELS[direction], callback_data=f"room:move:{direction}")]
            for direction in self.current_room.exits()
        ]
        items = self._visible_items()
        rows.extend(
            [InlineKeyboardButton(text=f"🔎 {item.name}", callback_data=f"room:inspect:{index}")]
            for index, item in enumerate(items)
        )
        rows.extend([
            [InlineKeyboardButton(text="👀 Осмотреться", callback_data="room:look")],
            [InlineKeyboardButton(text="❔ Помощь", callback_data="room:help")],
        ])
        return InlineKeyboardMarkup(inline_keyboard=rows)

    def _visible_items(self) -> list[Item]:
        return sorted(self.current_room.items, key=lambda item: item.name.casefold())

    def _look(self) -> str:
        room = self.current_room
        exits = room.exits()
        directions = ", ".join(self._direction_name(direction) for direction in exits) or "выходов не видно"
        items = [item.name for item in self._visible_items()]
        visible_items = ", ".join(items) if items else "рядом нет заметных предметов"
        return f"{room}\n\nПредметы: {visible_items}.\nМожно пройти: {directions}."

    def _inspect(self, item: str) -> str:
        found_item = self.current_room.items.find(item)
        if found_item is None:
            return f"Здесь не видно предмета «{item}». Осмотрись или перейди в другую часть комнаты."
        return f"🔎 {found_item.name}: {self.item_descriptions[found_item.name.lower()]}"

    def _move(self, direction: str) -> str:
        normalized = _DIRECTION_ALIASES.get(direction, direction)
        if normalized not in {"north", "south", "east", "west"}:
            return "Направление не распознано. Используй север, юг, восток или запад."
        destination = self.current_room.exit(normalized)
        if destination is None:
            return f"В направлении «{self._direction_name(normalized)}» прохода нет."
        self.current_area_id = next(
            area_id for area_id, room in self.areas.items() if room is destination
        )
        return f"Ты перемещаешься: {self._direction_name(normalized)}.\n\n{self._look()}"

    def _help(self) -> str:
        commands = self.config.get("commands", [])
        return "Команды исследования:\n" + "\n".join(f"• {command}" for command in commands)

    @staticmethod
    def _direction_name(direction: str) -> str:
        return {"north": "север", "south": "юг", "east": "восток", "west": "запад"}[direction]
