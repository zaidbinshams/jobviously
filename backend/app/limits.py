"""Limits that keep a free, public demo from being drained or knocked over.

- A per-visitor hourly limit on the requests that spend Gemini's free quota, and on PDF/LaTeX builds.
- A daily cap for everyone together on Gemini-using requests, so one busy day cannot use up the key.
- A cap on how many heavy jobs (OCR, LaTeX builds) run at once, so a small server does not run out of memory.

Everything is kept in this process's memory. That is enough because the app runs as a single process, and
restarting it only resets the counters. Nothing about visitors is written to disk.
"""

import math
import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from app.config import get_settings

HOUR_S = 3600
DAY_S = 86400
SLOT_WAIT_S = 20  # how long a request waits for a free heavy-job slot before it gets a "busy" answer
MAX_KEYS = 5000  # when more visitors than this are remembered, the ones idle for a day are forgotten


@dataclass(frozen=True)
class Rule:
    """At most `limit` uses of `key` in any window of `window_s` seconds."""

    key: str
    limit: int
    window_s: float


@dataclass(frozen=True)
class Blocked:
    key: str
    wait_s: float


class RateLimiter:
    """Counts uses per key over a sliding window."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, rules: list[Rule]) -> Blocked | None:
        """Record one use against every rule. If any rule is already full, record nothing and say which one."""
        now = self._clock()
        with self._lock:
            blocked: Blocked | None = None
            for rule in rules:
                hits = self._hits.get(rule.key)
                if hits is None:
                    continue
                while hits and hits[0] <= now - rule.window_s:
                    hits.popleft()
                if len(hits) >= rule.limit:
                    wait = hits[0] + rule.window_s - now
                    if blocked is None or wait > blocked.wait_s:
                        blocked = Blocked(rule.key, wait)
            if blocked is not None:
                return blocked
            for rule in rules:
                self._hits.setdefault(rule.key, deque()).append(now)
            if len(self._hits) > MAX_KEYS:
                self._forget_idle(now)
            return None

    def _forget_idle(self, now: float) -> None:
        for key in [key for key, hits in self._hits.items() if not hits or hits[-1] <= now - DAY_S]:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
GLOBAL_AI_KEY = "ai:everyone"


def client_ip(request: Request) -> str:
    """Who is asking. Behind a proxy that adds X-Forwarded-For, that is the address the proxy saw.

    A visitor can send X-Forwarded-For too, so only the entries our own proxies added can be trusted: those are
    the last ones. With TRUSTED_PROXY_HOPS=1 that is the last entry. With 0, the header is ignored.
    """
    peer = request.client.host if request.client else "unknown"
    hops = get_settings().trusted_proxy_hops
    if hops <= 0:
        return peer
    addresses = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",") if part.strip()]
    if not addresses:
        return peer
    return addresses[max(len(addresses) - hops, 0)]


def _refuse(blocked: Blocked) -> HTTPException:
    seconds = max(math.ceil(blocked.wait_s), 1)
    if blocked.key == GLOBAL_AI_KEY:
        detail = (
            "Jobviously's free AI allowance for today is used up. Please try again tomorrow, "
            "or run your own copy with your own Gemini key (the README explains how)."
        )
    else:
        minutes = max(math.ceil(seconds / 60), 1)
        detail = f"You have done this a lot in the last hour. Please try again in about {minutes} minute{'s' if minutes != 1 else ''}."
    return HTTPException(status_code=429, detail=detail, headers={"Retry-After": str(seconds)})


def limit_ai(request: Request) -> None:
    """For requests that may use Gemini: limited per visitor, and for everyone together per day."""
    settings = get_settings()
    rules = [
        Rule(f"ai:{client_ip(request)}", settings.rate_ai_per_hour, HOUR_S),
        Rule(GLOBAL_AI_KEY, settings.ai_daily_limit, DAY_S),
    ]
    blocked = limiter.hit(rules)
    if blocked is not None:
        raise _refuse(blocked)


def limit_build(request: Request) -> None:
    """For requests that build a PDF: limited per visitor."""
    rule = Rule(f"build:{client_ip(request)}", get_settings().rate_build_per_hour, HOUR_S)
    blocked = limiter.hit([rule])
    if blocked is not None:
        raise _refuse(blocked)


RESTORES_PER_HOUR = 20


def limit_restore(request: Request) -> None:
    """For restoring a saved copy: a few a visitor needs after a server reset, never many."""
    blocked = limiter.hit([Rule(f"restore:{client_ip(request)}", RESTORES_PER_HOUR, HOUR_S)])
    if blocked is not None:
        raise _refuse(blocked)


_slots = threading.Semaphore(get_settings().max_heavy_jobs)


def heavy_slot() -> Iterator[None]:
    """Hold one of the few heavy-job slots while the request runs. If none frees up soon, say the server is busy."""
    if not _slots.acquire(timeout=SLOT_WAIT_S):
        raise HTTPException(
            status_code=503,
            detail="The server is busy with other people's resumes. Please try again in a minute.",
            headers={"Retry-After": "30"},
        )
    try:
        yield
    finally:
        _slots.release()


# Use these in a route's `dependencies=[...]`. The limit is checked first, so a refused request never waits for a slot.
AI_LIMITS = [Depends(limit_ai), Depends(heavy_slot)]
BUILD_LIMITS = [Depends(limit_build), Depends(heavy_slot)]