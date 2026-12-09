import pytest

from senator_of_rome import __version__
from senator_of_rome.app import main as app_main


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        app_main(["--version"])

    assert exc_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_negative_seed_is_rejected() -> None:
    with pytest.raises(SystemExit) as exc_info:
        app_main(["--seed", "-1"])

    assert exc_info.value.code == 2
