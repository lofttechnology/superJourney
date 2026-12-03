"""Discovery and loading of independently configured riddle routes."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.domain.journey import Riddle, load_riddles


@dataclass(frozen=True)
class RiddleRoute:
    """A named route and its ordered riddles."""

    route_id: str
    title: str
    levels: list[Riddle]


def load_routes(directory: str | Path, legacy_path: str | Path | None = None) -> list[RiddleRoute]:
    """Load every ``levels.yaml`` found in an immediate route subdirectory.

    If no route directories exist, optionally load the legacy single YAML file
    so existing deployments using ``LEVELS_PATH`` keep working.
    """
    routes_dir = Path(directory)
    routes: list[RiddleRoute] = []
    if routes_dir.is_dir():
        for config_path in sorted(routes_dir.glob("*/levels.yaml")):
            route_id = config_path.parent.name
            raw: Any = yaml.safe_load(config_path.read_text(encoding="utf-8"))
            route_title = raw.get("route_title") if isinstance(raw, dict) else None
            if not isinstance(route_title, str) or not route_title.strip():
                welcome = raw.get("welcome", {}) if isinstance(raw, dict) else {}
                route_title = welcome.get("title") if isinstance(welcome, dict) else None
            if not isinstance(route_title, str) or not route_title.strip() or route_title.strip() == "Путешествие":
                route_title = route_id.replace("-", " ").replace("_", " ").title()
            routes.append(RiddleRoute(route_id, route_title.strip(), load_riddles(config_path)))

    if not routes and legacy_path is not None and Path(legacy_path).is_file():
        path = Path(legacy_path)
        route_id = path.stem
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        welcome = raw.get("welcome", {}) if isinstance(raw, dict) else {}
        title = welcome.get("title") if isinstance(welcome, dict) else None
        if not isinstance(title, str) or not title.strip():
            title = route_id.replace("-", " ").replace("_", " ").title()
        routes.append(RiddleRoute(route_id, title.strip(), load_riddles(path)))

    if not routes:
        raise RuntimeError(f"No route configurations found in {routes_dir}.")
    return routes
