from __future__ import annotations

import json
import os
import tempfile
from copy import deepcopy
from pathlib import Path
from typing import Any

from .data import LookupResult

DEFAULT_STATE: dict[str, Any] = {
    "settings": {
        "dock_side": "right",
        "dock_y": None,
        "auto_hide": True,
        "animate": True,
        "launch_at_startup": False,
    },
    "history": [],
    "favorites": [],
}


def app_data_dir() -> Path:
    override = os.getenv("FLOATLEX_DATA_DIR")
    if override:
        path = Path(override)
    else:
        base = os.getenv("APPDATA") or str(Path.home())
        path = Path(base) / "FloatLex"
    path.mkdir(parents=True, exist_ok=True)
    return path


class Store:
    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir or app_data_dir()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.data_dir / "state.json"
        self._state = deepcopy(DEFAULT_STATE)
        self.load()

    @property
    def settings(self) -> dict[str, Any]:
        return self._state["settings"]

    @property
    def history(self) -> list[dict[str, Any]]:
        return self._state["history"]

    @property
    def favorites(self) -> list[dict[str, Any]]:
        return self._state["favorites"]

    def load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            return
        if not isinstance(raw, dict):
            return
        settings = raw.get("settings")
        if isinstance(settings, dict):
            self._state["settings"].update(settings)
        for key in ("history", "favorites"):
            value = raw.get(key)
            if isinstance(value, list):
                self._state[key] = [item for item in value if isinstance(item, dict)]
        self.history[:] = self.history[:80]
        self.favorites[:] = self.favorites[:200]

    def save(self) -> None:
        payload = json.dumps(self._state, ensure_ascii=False, indent=2)
        descriptor, temp_path = tempfile.mkstemp(
            prefix=".state-", suffix=".json", dir=str(self.data_dir)
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_path, self.path)
        except OSError:
            try:
                os.unlink(temp_path)
            except OSError:
                pass

    def set_setting(self, key: str, value: Any, save: bool = True) -> None:
        self.settings[key] = value
        if save:
            self.save()

    def get_setting(self, key: str, default: Any = None) -> Any:
        return self.settings.get(key, default)

    def add_history(self, result: LookupResult) -> None:
        entry = result.to_history_entry()
        query_key = entry["query"].casefold()
        self.history[:] = [
            item
            for item in self.history
            if str(item.get("query", "")).casefold() != query_key
        ]
        self.history.insert(0, entry)
        del self.history[80:]
        self.save()

    def is_favorite(self, query: str) -> bool:
        key = query.strip().casefold()
        return any(str(item.get("query", "")).strip().casefold() == key for item in self.favorites)

    def toggle_favorite(self, result: LookupResult) -> bool:
        key = result.query.strip().casefold()
        for index, item in enumerate(self.favorites):
            if str(item.get("query", "")).strip().casefold() == key:
                del self.favorites[index]
                self.save()
                return False
        self.favorites.insert(0, result.to_history_entry())
        del self.favorites[200:]
        self.save()
        return True

    def remove_history_item(self, query: str) -> None:
        key = query.strip().casefold()
        self.history[:] = [
            item
            for item in self.history
            if str(item.get("query", "")).strip().casefold() != key
        ]
        self.save()

    def remove_favorite_item(self, query: str) -> None:
        key = query.strip().casefold()
        self.favorites[:] = [
            item
            for item in self.favorites
            if str(item.get("query", "")).strip().casefold() != key
        ]
        self.save()

    def clear_history(self) -> None:
        self.history.clear()
        self.save()

    def clear_favorites(self) -> None:
        self.favorites.clear()
        self.save()

