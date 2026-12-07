from senator_of_rome import __version__


def test_version_is_defined() -> None:
    assert __version__ == "0.1.0"


def test_version_has_semver_shape() -> None:
    parts = __version__.split(".")
    assert len(parts) == 3
    assert all(part.isdigit() for part in parts)
