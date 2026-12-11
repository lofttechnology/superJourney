"""Предметная модель путешествия и загрузка загадок из YAML."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Riddle:
    """Данные одной загадки и соответствующего ей уровня."""

    title: str
    question: str
    answer: str
    success_message: str
    map_label: str
    options: tuple[str, ...]
    time_limit_seconds: int
    exploration: dict[str, Any] | None = None


def load_riddles(path: str | Path) -> list[Riddle]:
    """Загрузить и проверить определения уровней из YAML."""
    config_path = Path(path)
    try:
        raw: Any = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise RuntimeError(f"Levels configuration not found: {config_path}") from exc
    except yaml.YAMLError as exc:
        raise RuntimeError(f"Invalid YAML in levels configuration: {exc}") from exc

    if not isinstance(raw, dict) or not isinstance(raw.get("levels"), list) or not raw["levels"]:
        raise RuntimeError("Levels YAML must contain a non-empty 'levels' list.")

    levels: list[Riddle] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(raw["levels"], start=1):
        if not isinstance(item, dict):
            raise RuntimeError(f"Level {index} must be a mapping.")
        level_id = str(item.get("id", index))
        if level_id in seen_ids:
            raise RuntimeError(f"Duplicate level id: {level_id}")
        seen_ids.add(level_id)

        title = _required_string(item, "title", index)
        question = _required_string(item, "question", index)
        answer = str(item.get("answer", "")).strip()
        if not answer:
            raise RuntimeError(f"Level {index} must define a non-empty answer.")
        options_raw = item.get("options", [answer])
        if not isinstance(options_raw, list) or not options_raw:
            raise RuntimeError(f"Level {index} options must be a non-empty list.")
        options = tuple(dict.fromkeys(str(option).strip() for option in options_raw))
        if answer not in options:
            options = (*options, answer)
        if any(not option for option in options):
            raise RuntimeError(f"Level {index} options cannot be empty.")
        time_limit = item.get("time_limit_seconds", 30)
        if not isinstance(time_limit, int) or time_limit < 1:
            raise RuntimeError(f"Level {index} time_limit_seconds must be a positive integer.")

        exploration = item.get("exploration")
        if exploration is not None:
            _validate_exploration(exploration, index)

        levels.append(
            Riddle(
                title=title,
                question=question,
                answer=answer,
                success_message=str(item.get("success_message", "✅ Верно! Уровень пройден.")),
                map_label=str(item.get("map_label", f"📍 {title}")),
                options=options,
                time_limit_seconds=time_limit,
                exploration=exploration,
            )
        )
    return levels


def _validate_exploration(value: Any, index: int) -> None:
    if not isinstance(value, dict):
        raise RuntimeError(f"Level {index} exploration must be a mapping.")
    areas = value.get("areas")
    if not isinstance(areas, list) or not areas:
        raise RuntimeError(f"Level {index} exploration must define a non-empty areas list.")
    area_ids = {area.get("id") for area in areas if isinstance(area, dict)}
    if len(area_ids) != len(areas) or None in area_ids:
        raise RuntimeError(f"Level {index} exploration areas must have unique ids.")
    if value.get("start_area") not in area_ids:
        raise RuntimeError(f"Level {index} exploration start_area must match an area id.")
    for area in areas:
        if not isinstance(area.get("description"), str) or not area["description"].strip():
            raise RuntimeError(f"Level {index} exploration areas need descriptions.")
        if not isinstance(area.get("exits", {}), dict):
            raise RuntimeError(f"Level {index} exploration exits must be a mapping.")
        for destination in area.get("exits", {}).values():
            if destination not in area_ids:
                raise RuntimeError(f"Level {index} exploration exit points to an unknown area.")
        items = area.get("items", [])
        if not isinstance(items, list):
            raise RuntimeError(f"Level {index} exploration items must be a list.")
        for item in items:
            if not isinstance(item, dict) or not item.get("name") or not item.get("description"):
                raise RuntimeError(f"Level {index} exploration items need a name and description.")


def _required_string(item: dict[str, Any], key: str, index: int) -> str:
    value = item.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RuntimeError(f"Level {index} must define a non-empty '{key}'.")
    return value.strip()
