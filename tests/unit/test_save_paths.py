from __future__ import annotations

from pathlib import Path

import pytest

from senator_of_rome.application.ports.saves import SaveSlot, SaveSlotKind
from senator_of_rome.infrastructure.persistence.paths import (
    SAVE_DIR_ENV,
    SavePaths,
    default_save_dir,
)


def test_env_variable_overrides_the_platform_default(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv(SAVE_DIR_ENV, str(tmp_path / "custom"))
    assert default_save_dir() == tmp_path / "custom"


def test_windows_default_uses_local_app_data() -> None:
    env = {"LOCALAPPDATA": r"C:\Users\test\AppData\Local"}
    expected = Path(r"C:\Users\test\AppData\Local") / "SenatorOfRome" / "saves"
    assert default_save_dir(env=env, platform="win32") == expected


def test_linux_default_uses_xdg_data_home() -> None:
    env = {"XDG_DATA_HOME": "/home/test/.local/share"}
    expected = Path("/home/test/.local/share") / "SenatorOfRome" / "saves"
    assert default_save_dir(env=env, platform="linux") == expected


def test_slot_file_names_are_stable() -> None:
    assert SaveSlot(SaveSlotKind.AUTOSAVE, 0).file_name == "autosave_0.json"
    assert SaveSlot(SaveSlotKind.AUTOSAVE, 2).file_name == "autosave_2.json"
    assert SaveSlot(SaveSlotKind.QUICKSAVE).file_name == "quicksave.json"
    assert SaveSlot(SaveSlotKind.MANUAL, 3).file_name == "manual_3.json"


def test_save_paths_join_the_slot_name(tmp_path: Path) -> None:
    paths = SavePaths(tmp_path)
    slot = SaveSlot(SaveSlotKind.QUICKSAVE)
    assert paths.path_for(slot) == tmp_path / "quicksave.json"


@pytest.mark.parametrize(
    ("kind", "index"),
    [
        (SaveSlotKind.AUTOSAVE, -1),
        (SaveSlotKind.AUTOSAVE, 3),
        (SaveSlotKind.QUICKSAVE, 1),
        (SaveSlotKind.MANUAL, 0),
        (SaveSlotKind.MANUAL, 100),
    ],
)
def test_invalid_slot_indices_are_rejected(kind: SaveSlotKind, index: int) -> None:
    with pytest.raises(ValueError):
        SaveSlot(kind, index)
