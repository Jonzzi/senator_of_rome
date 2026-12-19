from __future__ import annotations

import threading
import time

import pytest

from senator_of_rome.application.narrative_service import NarrativeResult
from senator_of_rome.application.ports.narrative import (
    NarrativeResponse,
    NarrativeSource,
)
from senator_of_rome.application.ports.narrative_tasks import NarrativeTaskOutcome
from senator_of_rome.infrastructure.narrative.worker import ThreadedNarrativeRunner


def _result(text: str = "Текст пересказа.") -> NarrativeResult:
    return NarrativeResult(
        response=NarrativeResponse(text=text),
        source=NarrativeSource.LLM,
    )


def _wait_for_outcomes(
    runner: ThreadedNarrativeRunner,
    count: int,
    *,
    timeout: float = 3.0,
) -> tuple[NarrativeTaskOutcome, ...]:
    deadline = time.monotonic() + timeout
    outcomes: list[NarrativeTaskOutcome] = []
    while len(outcomes) < count and time.monotonic() < deadline:
        outcomes.extend(runner.poll())
        if len(outcomes) < count:
            time.sleep(0.005)
    assert len(outcomes) == count, f"expected {count} outcomes, got {len(outcomes)}"
    return tuple(outcomes)


def test_worker_runs_job_off_caller_thread_and_returns_result() -> None:
    runner = ThreadedNarrativeRunner()
    caller_thread = threading.get_ident()
    worker_threads: list[int] = []
    expected = _result("Готовый пересказ.")

    def run() -> NarrativeResult:
        worker_threads.append(threading.get_ident())
        return expected

    try:
        runner.submit(key="task_ready", generation=2, run=run)
        outcomes = _wait_for_outcomes(runner, 1)
    finally:
        runner.close()

    outcome = outcomes[0]
    assert outcome.key == "task_ready"
    assert outcome.generation == 2
    assert outcome.result is expected
    assert outcome.error is None
    assert worker_threads and worker_threads[0] != caller_thread


def test_worker_survives_job_exceptions_and_processes_later_jobs() -> None:
    runner = ThreadedNarrativeRunner()

    def fail() -> NarrativeResult:
        raise ValueError("boom")

    try:
        runner.submit(key="task_fail", generation=1, run=fail)
        runner.submit(key="task_ok", generation=2, run=lambda: _result("После ошибки."))
        outcomes = _wait_for_outcomes(runner, 2)
    finally:
        runner.close()

    by_key = {outcome.key: outcome for outcome in outcomes}
    assert by_key["task_fail"].generation == 1
    assert by_key["task_fail"].result is None
    assert by_key["task_fail"].error is not None
    assert "ValueError: boom" in by_key["task_fail"].error
    assert by_key["task_ok"].generation == 2
    assert by_key["task_ok"].result is not None
    assert by_key["task_ok"].result.response.text == "После ошибки."
    assert by_key["task_ok"].error is None


def test_worker_submit_is_non_blocking_while_another_job_runs() -> None:
    runner = ThreadedNarrativeRunner()
    gate = threading.Event()
    started = threading.Event()

    def slow() -> NarrativeResult:
        started.set()
        gate.wait(5)
        return _result("Медленный.")

    try:
        runner.submit(key="task_slow", generation=0, run=slow)
        assert started.wait(1)
        begin = time.monotonic()
        runner.submit(key="task_next", generation=0, run=lambda: _result("Следующий."))
        elapsed = time.monotonic() - begin
        assert elapsed < 0.5
        assert runner.poll() == ()
    finally:
        gate.set()

    try:
        outcomes = _wait_for_outcomes(runner, 2)
    finally:
        runner.close()
    assert [outcome.key for outcome in outcomes] == ["task_slow", "task_next"]


def test_worker_cancel_pending_drops_queued_jobs_but_finishes_running_one() -> None:
    runner = ThreadedNarrativeRunner()
    gate = threading.Event()
    started = threading.Event()
    second_started = threading.Event()

    def first() -> NarrativeResult:
        started.set()
        gate.wait(5)
        return _result("Первый.")

    def second() -> NarrativeResult:
        second_started.set()
        return _result("Второй.")

    runner.submit(key="task_first", generation=0, run=first)
    assert started.wait(1)
    try:
        runner.submit(key="task_second", generation=0, run=second)
        runner.cancel_pending()
    finally:
        gate.set()

    try:
        outcomes = _wait_for_outcomes(runner, 1)
        assert not second_started.wait(0.1)
    finally:
        runner.close()

    assert [outcome.key for outcome in outcomes] == ["task_first"]
    assert outcomes[0].result is not None
    assert outcomes[0].result.response.text == "Первый."


def test_worker_close_is_immediate_and_rejects_new_submissions() -> None:
    runner = ThreadedNarrativeRunner()
    gate = threading.Event()
    started = threading.Event()

    def slow() -> NarrativeResult:
        started.set()
        gate.wait(5)
        return _result()

    try:
        runner.submit(key="task_in_flight", generation=0, run=slow)
        assert started.wait(1)
        begin = time.monotonic()
        runner.close()
        elapsed = time.monotonic() - begin
        assert elapsed < 0.5
        runner.close()
        with pytest.raises(RuntimeError):
            runner.submit(key="task_late", generation=0, run=lambda: _result())
    finally:
        gate.set()
