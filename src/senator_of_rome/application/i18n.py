"""Localized value formatting shared by application view assembly."""

from __future__ import annotations

from senator_of_rome.application.ports.content import ContentPort


def russian_plural_form(number: int) -> str:
    """Return the Russian plural category for a cardinal number.

    The result is one of ``one``, ``few`` or ``many`` and follows the standard
    Russian rules: 11-14 take ``many`` regardless of the last digit; 1, 21, 31
    take ``one``; 2-4, 22-24 take ``few``; everything else takes ``many``.
    """
    absolute = abs(number)
    if 11 <= absolute % 100 <= 14:
        return "many"
    remainder = absolute % 10
    if remainder == 1:
        return "one"
    if remainder in (2, 3, 4):
        return "few"
    return "many"


def format_age(content: ContentPort, age: int, *, scope: str = "ui.family") -> str:
    """Format an age with the correct Russian noun form."""
    form = russian_plural_form(age)
    return content.text(f"{scope}.age_{form}").format(age=age)
