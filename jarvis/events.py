"""Tiny event bus.

Every subsystem publishes here (transcripts, route decisions, TTS state,
metrics) and the V.A.U.L.T. dashboard subscribes to mirror the whole pipeline
live. Thread-safe: voice runs in its own thread, the dashboard in asyncio.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Event:
    kind: str                 # e.g. "stt.final", "route.decision", "tts.start"
    data: dict[str, Any] = field(default_factory=dict)
    ts: float = field(default_factory=time.time)

    def as_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "data": self.data, "ts": self.ts}


class EventBus:
    def __init__(self, history: int = 200):
        self._subs: list[Callable[[Event], None]] = []
        self._lock = threading.Lock()
        self.history: deque[Event] = deque(maxlen=history)

    def subscribe(self, fn: Callable[[Event], None]) -> Callable[[], None]:
        with self._lock:
            self._subs.append(fn)

        def unsubscribe():
            with self._lock:
                if fn in self._subs:
                    self._subs.remove(fn)

        return unsubscribe

    def publish(self, kind: str, **data: Any) -> Event:
        event = Event(kind=kind, data=data)
        with self._lock:
            self.history.append(event)
            subs = list(self._subs)
        for fn in subs:
            try:
                fn(event)
            except Exception:
                pass  # a broken subscriber must never stall the voice loop
        return event


class Metrics:
    """Rolling counters surfaced on the dashboard."""

    def __init__(self):
        self._lock = threading.Lock()
        self.counters: dict[str, int] = {}
        self.timings: dict[str, deque[float]] = {}

    def incr(self, name: str, by: int = 1):
        with self._lock:
            self.counters[name] = self.counters.get(name, 0) + by

    def timing(self, name: str, seconds: float):
        with self._lock:
            self.timings.setdefault(name, deque(maxlen=50)).append(seconds)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "counters": dict(self.counters),
                "timings": {
                    k: {"avg": sum(v) / len(v), "last": v[-1], "n": len(v)}
                    for k, v in self.timings.items() if v
                },
            }
