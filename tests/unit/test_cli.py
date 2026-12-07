import pytest

from senator_of_rome import __version__
from senator_of_rome.app import main as app_main
from senator_of_rome.presentation.cli.main import main


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])

    assert exc_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_banner(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 0
    assert f"Senator of Rome {__version__}" in capsys.readouterr().out


def test_application_entry_point(capsys: pytest.CaptureFixture[str]) -> None:
    assert app_main([]) == 0
    assert f"Senator of Rome {__version__}" in capsys.readouterr().out
