"""Single-thread background runner for optional narrative requests."""

from __future__ import annotations

import queue
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from senator_of_rome.application.narrative_service import NarrativeResult
from senator_of_rome.application.ports.narrative_tasks import NarrativeTaskOutcome


@dataclass(frozen=True, slots=True)
class _Job:
    key: str
    generation: int
    run: Callable[[], NarrativeResult]


class ThreadedNarrativeRunner:
    """Run narrative requests serially on a daemon worker thread.

    ``submit`` never blocks and ``close`` never waits for an in-flight HTTP
    request, so closing the game during a slow provider call is immediate.
    """

    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._pending: deque[_Job] = deque()
        self._closed = False
        self._done: queue.Queue[NarrativeTaskOutcome] = queue.Queue()
        self._thread = threading.Thread(
            target=self._run,
            name="senator-narrative",
            daemon=True,
        )
        self._thread.start()

    def submit(
        self,
        *,
        key: str,
        generation: int,
        run: Callable[[], NarrativeResult],
    ) -> None:
        """Enqueue one request without waiting for the worker."""
        with self._condition:
            if self._closed:
                raise RuntimeError("narrative worker is closed")
            self._pending.append(_Job(key=key, generation=generation, run=run))
            self._condition.notify()

    def poll(self) -> tuple[NarrativeTaskOutcome, ...]:
        """Return all completed outcomes available right now."""
        outcomes: list[NarrativeTaskOutcome] = []
        while True:
            try:
                outcomes.append(self._done.get_nowait())
            except queue.Empty:
                return tuple(outcomes)

    def cancel_pending(self) -> None:
        """Discard queued jobs that have not started yet."""
        with self._condition:
            self._pending.clear()

    def close(self) -> None:
        """Signal the daemon worker to exit without waiting for it."""
        with self._condition:
            if self._closed:
                return
            self._closed = True
            self._pending.clear()
            self._condition.notify_all()

    # -- worker loop ------------------------------------------------------

    def _run(self) -> None:
        while True:
            with self._condition:
                while not self._pending and not self._closed:
                    self._condition.wait()
                if self._closed and not self._pending:
                    return
                job = self._pending.popleft()
            try:
                result = job.run()
            except Exception as exc:  # noqa: BLE001 - worker must survive any task error
                outcome = NarrativeTaskOutcome(
                    key=job.key,
                    generation=job.generation,
                    error=f"{type(exc).__name__}: {exc}",
                )
            else:
                outcome = NarrativeTaskOutcome(
                    key=job.key,
                    generation=job.generation,
                    result=result,
                )
            self._done.put(outcome)
