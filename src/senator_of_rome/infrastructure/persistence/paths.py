"""Save directory resolution and slot paths."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from senator_of_rome.application.ports.saves import SaveSlot

SAVE_DIR_ENV = "SENATOR_OF_ROME_SAVE_DIR"
APP_DIR_NAME = "SenatorOfRome"
SAVE_DIR_NAME = "saves"


def default_save_dir(
    *,
    env: Mapping[str, str] | None = None,
    platform: str | None = None,
) -> Path:
    """Return the per-user save directory.

    ``SENATOR_OF_ROME_SAVE_DIR`` overrides the platform default. On Windows the
    default is ``%LOCALAPPDATA%\\SenatorOfRome\\saves``.
    """
    environment = os.environ if env is None else env
    override = environment.get(SAVE_DIR_ENV)
    if override:
        return Path(override).expanduser()

    platform = sys.platform if platform is None else platform
    if platform == "win32":
        local_app_data = environment.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    elif platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        xdg_data_home = environment.get("XDG_DATA_HOME")
        base = Path(xdg_data_home) if xdg_data_home else Path.home() / ".local" / "share"
    return base / APP_DIR_NAME / SAVE_DIR_NAME


@dataclass(frozen=True, slots=True)
class SavePaths:
    """Root directory of campaign saves."""

    root: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", Path(self.root))

    def path_for(self, slot: SaveSlot) -> Path:
        """Return the file path for a slot."""
        return self.root / slot.file_name
