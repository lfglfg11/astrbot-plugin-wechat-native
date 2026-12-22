"""Bounded, account/thread-local automatic reply circuit breaker."""

import asyncio
import hashlib
import math
import time
import unicodedata
from collections import OrderedDict, deque
from dataclasses import dataclass, field

from astrbot.api import logger

from .config import NativeConfig

MAX_THREADS = 1024


@dataclass
class Trace:
    events: deque = field(default_factory=lambda: deque(maxlen=64))


def fingerprint(text):
    text = " ".join(unicodedata.normalize("NFKC", text[:1024]).casefold().split())[:256]
    if text and len(text) < 3:
        return frozenset([hashlib.sha256(text.encode()).digest()[:8]])
    return (
        frozenset(
            hashlib.sha256(text[i : i + 3].encode()).digest()[:8]
            for i in range(max(0, len(text) - 2))
        )
        if text
        else frozenset()
    )


def similar(left, right, threshold):
    return bool(left and right) and len(left & right) / len(left | right) >= threshold


class LoopGuard:
    def __init__(
        self,
        state,
        account,
        *,
        clock=time.time,
        window: int = NativeConfig.loop_guard_window_seconds,
        hard_limit: int = NativeConfig.loop_guard_hard_limit,
        cooldown: int = NativeConfig.loop_guard_cooldown_seconds,
    ):
        self.window, self.hard_limit, self.cooldown = window, hard_limit, cooldown
        self.state, self.account, self.clock = state, account, clock
        self.traces = OrderedDict()
        # Fixed stripes bound lock storage even under a flood of new Thread IDs.
        self.locks = [asyncio.Lock() for _ in range(256)]

    def gate(self, thread):
        digest = hashlib.sha256(thread.encode()).digest()
        return self.locks[int.from_bytes(digest[:2]) % len(self.locks)]

    def blocked(self, thread):
        return self.remaining(thread) > 0

    def _trace(self, thread):
        now = self.clock()
        trace = self.traces.pop(thread, Trace())
        while trace.events and trace.events[0][0] <= now - self.window:
            trace.events.popleft()
        self.traces[thread] = trace
        while len(self.traces) > MAX_THREADS:
            self.traces.popitem(last=False)
        return trace

    def log_context(self, thread):
        account = hashlib.sha256(self.account.encode()).hexdigest()[:12]
        chat = hashlib.sha256(f"{self.account}:{thread}".encode()).hexdigest()[:12]
        return f"account={account} session={chat}"

    def remaining(self, thread) -> int:
        return max(0, math.ceil(self.state.cooldown(self.account, thread) - self.clock()))

    def trip(self, thread, rule, count=0):
        now = self.clock()
        until = now + self.cooldown
        self.state.set_cooldown(self.account, thread, until, now=now)
        self._report_trip(thread, rule, count, until)

    def _report_trip(self, thread, rule, count, until):
        self.traces.pop(thread, None)
        logger.warning(
            "WeChat Native 静默熔断：%s rule=%s count=%s/%s window=%ss blocked_until=%s",
            self.log_context(thread),
            rule,
            count,
            3 if rule == "repeat_loop" else self.hard_limit,
            self.window,
            time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(until)),
        )

    def incoming(self, thread, message_id, text):
        trace = self._trace(thread)
        if not any(row[2] == message_id and row[1] == "in" for row in trace.events):
            trace.events.append((self.clock(), "in", message_id, fingerprint(text), None))

    def outgoing(self, thread, message_id, text, *, trigger=None):
        if self.blocked(thread):
            return
        # Each proactive send has its own idempotency key, shared by receipt replays.
        identity = f"in:{trigger}" if trigger else f"out:{message_id}"
        key = hashlib.sha256(identity.encode()).digest()
        now = self.clock()
        until = now + self.cooldown
        count = self.state.record_loop_trigger(
            self.account, thread, key, now, self.window, self.hard_limit, until
        )
        if count is None:
            return
        if count >= self.hard_limit:
            self._report_trip(thread, "hard_limit", count, until)
            return
        trace = self._trace(thread)
        trace.events.append((now, "out", message_id, fingerprint(text), trigger))
        rounds = list(trace.events)[-6:]
        if len(rounds) != 6 or [row[1] for row in rounds] != ["in", "out"] * 3:
            return
        if any(rounds[i + 1][4] != rounds[i][2] for i in (0, 2, 4)):
            return
        fast = all(0 <= rounds[i + 1][0] - rounds[i][0] <= 10 for i in (0, 2, 4))
        threshold = 0.7 if fast else 0.9
        if all(similar(rounds[i][3], rounds[i + 2][3], threshold) for i in range(4)):
            self.trip(thread, "repeat_loop", 3)
