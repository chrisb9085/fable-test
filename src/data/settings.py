"""User preferences, persisted as JSON next to the database.

Kept deliberately small and dependency-free: appearance settings only, read
once at startup and rewritten whenever the user changes something. A corrupt
or missing file falls back to defaults rather than failing to launch.
"""

import json
import os
from dataclasses import asdict, dataclass

DEFAULT_SETTINGS_PATH = "settings.json"


@dataclass
class Settings:
    theme: str = "light"
    font_family: str = "System Default"
    font_size: int = 10

    @classmethod
    def load(cls, path: str = DEFAULT_SETTINGS_PATH) -> "Settings":
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            # Missing, unreadable, or malformed: start from defaults
            return cls()
        if not isinstance(data, dict):
            return cls()
        settings = cls()
        # Copy field by field, keeping the default whenever the stored value is
        # missing or the wrong type, so a hand-edited file can't break startup.
        if isinstance(data.get("theme"), str):
            settings.theme = data["theme"]
        if isinstance(data.get("font_family"), str):
            settings.font_family = data["font_family"]
        if isinstance(data.get("font_size"), int) and not isinstance(
            data.get("font_size"), bool
        ):
            settings.font_size = data["font_size"]
        return settings

    def save(self, path: str = DEFAULT_SETTINGS_PATH) -> None:
        """Write settings, ignoring failures — preferences are not worth a crash."""
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(asdict(self), fh, indent=2)
        except OSError:
            pass
