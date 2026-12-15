from __future__ import annotations

import pytest

from senator_of_rome.application.i18n import format_age, russian_plural_form
from senator_of_rome.content.registry import ContentRegistry


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        (0, "many"),
        (1, "one"),
        (2, "few"),
        (4, "few"),
        (5, "many"),
        (11, "many"),
        (12, "many"),
        (14, "many"),
        (21, "one"),
        (22, "few"),
        (25, "many"),
        (101, "one"),
        (111, "many"),
        (112, "many"),
    ],
)
def test_russian_plural_form(number: int, expected: str) -> None:
    assert russian_plural_form(number) == expected


@pytest.mark.parametrize(
    ("age", "expected"),
    [
        (1, "1 год"),
        (2, "2 года"),
        (5, "5 лет"),
        (11, "11 лет"),
        (21, "21 год"),
        (22, "22 года"),
    ],
)
def test_format_age_uses_russian_noun_forms(
    registry: ContentRegistry,
    age: int,
    expected: str,
) -> None:
    assert format_age(registry, age) == expected


def test_format_age_can_use_the_dynasty_select_scope(registry: ContentRegistry) -> None:
    assert format_age(registry, 2, scope="ui.dynasty_select") == "2 года"
