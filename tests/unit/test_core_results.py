from __future__ import annotations

import pytest

from senator_of_rome.core.results import ErrorInfo, Result, ResultUnwrapError


def _error() -> ErrorInfo:
    return ErrorInfo(
        code="not_enough_ap",
        localization_key="command.rejected.not_enough_ap",
        details={"required": 3},
    )


def test_error_info_validates_and_freezes_details() -> None:
    error = _error()
    assert error.code == "not_enough_ap"
    assert error.details["required"] == 3
    with pytest.raises(TypeError):
        error.details["required"] = 4  # type: ignore[index]
    with pytest.raises(ValueError):
        ErrorInfo(code="", localization_key="key")
    with pytest.raises(ValueError):
        ErrorInfo(code="code", localization_key="")


def test_success_result() -> None:
    result = Result.ok(42)
    assert result.is_ok
    assert not result.is_err
    assert result.error is None
    assert result.unwrap() == 42
    assert result.unwrap_or(0) == 42
    assert repr(result) == "Result.ok(42)"


def test_successful_none_is_allowed() -> None:
    result: Result[None] = Result.ok(None)
    assert result.is_ok
    assert result.unwrap() is None


def test_failure_result() -> None:
    error = _error()
    result: Result[int] = Result.fail(error)
    assert result.is_err
    assert not result.is_ok
    assert result.error is error
    assert result.unwrap_or(7) == 7
    assert repr(result).startswith("Result.fail(")
    with pytest.raises(ResultUnwrapError) as raised:
        result.unwrap()
    assert raised.value.error is error


def test_map_transforms_success_and_preserves_failure() -> None:
    assert Result.ok(5).map(lambda value: value * 2).unwrap() == 10

    error = _error()
    failed: Result[int] = Result.fail(error)
    mapped = failed.map(lambda value: value * 2)
    assert mapped.is_err
    assert mapped.error is error


def test_result_cannot_be_ok_and_failed() -> None:
    with pytest.raises(ValueError):
        Result(True, 1, _error())
    with pytest.raises(ValueError):
        Result(False, None, None)
    with pytest.raises(ValueError):
        Result(False, 1, _error())
