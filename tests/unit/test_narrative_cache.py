from __future__ import annotations

from pathlib import Path

from senator_of_rome.application.ports.narrative import (
    NarrativePromise,
    NarrativeResponse,
    NarrativeTone,
)
from senator_of_rome.infrastructure.narrative.cache import (
    JsonNarrativeCache,
    MemoryNarrativeCache,
    NullNarrativeCache,
    default_narrative_cache_path,
)


def _response(text: str = "Ответ.") -> NarrativeResponse:
    return NarrativeResponse(
        text=text,
        tone=NarrativeTone.FORMAL,
        used_claim_ids=("claim_000001",),
        promises=(NarrativePromise.SUPPORT,),
    )


def test_memory_cache_is_lru_bounded() -> None:
    cache = MemoryNarrativeCache(max_entries=2)
    first = _response("Первый.")
    second = _response("Второй.")
    third = _response("Третий.")

    cache.put("a", first)
    cache.put("b", second)
    assert cache.get("a") == first
    cache.put("c", third)

    assert cache.get("a") == first
    assert cache.get("b") is None
    assert cache.get("c") == third


def test_json_cache_persists_validated_responses(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "narrative.json"
    response = _response("Сохранённый ответ.")
    first = JsonNarrativeCache(path, max_entries=4)
    first.put("key-1", response)

    raw = path.read_text(encoding="utf-8")
    assert "Сохранённый ответ." in raw
    assert "claim_000001" in raw

    second = JsonNarrativeCache(path, max_entries=4)
    assert second.get("key-1") == response


def test_json_cache_ignores_corruption_and_invalid_entries(tmp_path: Path) -> None:
    path = tmp_path / "narrative.json"
    path.write_text("{not json", encoding="utf-8")

    cache = JsonNarrativeCache(path, max_entries=4)
    assert cache.get("anything") is None

    cache.put("valid", _response())
    raw = path.read_text(encoding="utf-8")
    assert "Ответ." in raw

    path.write_text(
        '{"format": 1, "entries": {"good": {"text": "Текст", "tone": "neutral"}, '
        '"bad": {"text": "Текст", "unknown": true}}}',
        encoding="utf-8",
    )
    reloaded = JsonNarrativeCache(path, max_entries=4)
    assert reloaded.get("good") == NarrativeResponse(text="Текст")
    assert reloaded.get("bad") is None


def test_null_cache_never_stores_anything() -> None:
    cache = NullNarrativeCache()
    cache.put("key", _response())
    assert cache.get("key") is None


def test_default_cache_path_lives_next_to_saves() -> None:
    env = {"LOCALAPPDATA": r"C:\Users\test\AppData\Local"}

    path = default_narrative_cache_path(env=env, platform="win32")

    expected = Path(r"C:\Users\test\AppData\Local") / "SenatorOfRome" / "cache" / "narrative.json"
    assert path == expected
