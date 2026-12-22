import asyncio
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
from astrbot.api.event import MessageChain
from astrbot.api.message_components import Image, Plain, Record
from astrbot.core.platform.astr_message_event import current_message_event, event_context
from astrbot.core.star.context import Context
from conftest import module
from test_adapter import (
    make_adapter,
    native_event,
    no_telemetry,  # noqa: F401
)
from test_voice import WAV


async def test_hard_limit_silences_pending_replies_and_persists(serve, tmp_path):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        # Different response contents must still hit the hard cap.
        results = await asyncio.gather(
            *[adapter.send_chain("peer", MessageChain([Plain(str(i))])) for i in range(12)]
        )
        assert sum(results) == 8
        assert len(sent) == 8
        await adapter.process_native_event(native_event(msg))
        assert queue.empty()
        assert adapter.state.cursor == "1"
        assert adapter.state.message_status(msg["id"]) == "ignored"
        assert await adapter.send_chain("other", MessageChain([Plain("ok")]))
        state_path = adapter.state.db.execute("PRAGMA database_list").fetchone()[2]
        await adapter.terminate()
        state = module("state").StateStore(Path(state_path))
        guard = module("loop_guard").LoopGuard(state, "a")
        assert guard.blocked("peer")
        assert not guard.blocked("other")
        state.close()
    finally:
        await adapter.terminate()


async def test_cooldown_expiry_and_replay_do_not_count(tmp_path):
    clock = [1000.0]
    state = module("state").StateStore(tmp_path / "state.sqlite3")
    guard = module("loop_guard").LoopGuard(state, "a", clock=lambda: clock[0])
    try:
        for i in range(8):
            guard.outgoing("peer", str(i), "reply")
            guard.outgoing("peer", str(i), "reply")
        assert guard.blocked("peer")
        clock[0] += 601
        assert not guard.blocked("peer")
        assert not module("loop_guard").LoopGuard(state, "b").blocked("peer")
    finally:
        state.close()


async def test_queued_event_cannot_reply_after_trip(serve, tmp_path):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        await adapter.process_native_event(native_event(msg))
        event = queue.get_nowait()
        for i in range(8):
            await adapter.send_chain("peer", MessageChain([Plain(str(i))]))
        await event.send(MessageChain([Plain("late generated answer")]))
        assert len(sent) == 8
        assert event.is_stopped()
        assert adapter.state.message_status(msg["id"]) == "no_reply"
        # Recall events still advance their cursor during cooldown.
        await adapter.process_native_event(
            {
                "cursor": "2",
                "kind": "message.recalled",
                "data": {"threadId": "peer", "messageId": msg["id"], "serverId": "900"},
            }
        )
        assert adapter.state.cursor == "2"
        assert adapter.state.message_status(msg["id"]) == "recalled"
    finally:
        await adapter.terminate()


async def test_repeating_round_trips_trip_before_hard_cap(tmp_path):
    state = module("state").StateStore(tmp_path / "loop.sqlite3")
    guard = module("loop_guard").LoopGuard(state, "a", clock=lambda: 1000)
    try:
        for i in range(3):
            guard.incoming("peer", str(i), "  Ｈｅｌｌｏ   世界 ")
            guard.outgoing("peer", f"out-{i}", "你好 世界", trigger=str(i))
        assert guard.blocked("peer")
        assert not guard.blocked("other")
    finally:
        state.close()


async def test_inbound_flood_and_ordinary_conversation_do_not_trip(tmp_path):
    state = module("state").StateStore(tmp_path / "loop.sqlite3")
    guard = module("loop_guard").LoopGuard(state, "a", clock=lambda: 1000)
    try:
        for i in range(100):
            guard.incoming("peer", str(i), "同样的话")
        assert not guard.blocked("peer")
        for i in range(3):
            guard.incoming("other", str(i), ["今天好吗", "几点吃饭", "晚安"][i])
            guard.outgoing("other", f"out-{i}", ["挺好", "十二点", "好梦"][i], trigger=str(i))
        assert not guard.blocked("other")
    finally:
        state.close()


async def test_adapter_associates_repeated_replies_with_real_incoming(serve, tmp_path):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        for i in range(3):
            msg.update(id=f"in-{i}", serverId=str(900 + i), body="hello")
            await adapter.process_native_event(native_event(msg, str(i + 1)))
            await queue.get_nowait().send(MessageChain([Plain("hi")]))
        assert len(sent) == 3
        assert adapter.loop_guard.blocked("peer")
        msg.update(id="in-4", serverId="904")
        await adapter.process_native_event(native_event(msg, "4"))
        assert queue.empty()
        assert adapter.state.cursor == "4"
    finally:
        await adapter.terminate()


@pytest.mark.parametrize(
    "component",
    [Plain("summary or command"), Image.fromBytes(b"image"), Record(file="missing.wav")],
)
async def test_all_outbound_component_types_are_silent_during_cooldown(serve, tmp_path, component):
    adapter, _, _, sent = await make_adapter(serve, tmp_path)
    try:
        adapter.loop_guard.trip("peer", "test")
        assert not await adapter.send_chain("peer", MessageChain([component]))
        assert sent == []
    finally:
        await adapter.terminate()


async def test_muted_event_does_not_overwrite_an_existing_failure(serve, tmp_path):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        await adapter.process_native_event(native_event(msg))
        event = queue.get_nowait()
        adapter.state.mark_message(msg["id"], "needs_review")
        adapter.loop_guard.trip("peer", "test")
        await event.send(MessageChain([Plain("late reply")]))
        assert event.is_stopped()
        assert adapter.state.message_status(msg["id"]) == "needs_review"
        assert not sent
    finally:
        await adapter.terminate()


@pytest.mark.parametrize("change", ["ended", "recalled", "replay", "ended_before_accept"])
async def test_voice_receipts_count_once(serve, tmp_path, monkeypatch, change):
    adapter, queue, msg, _ = await make_adapter(serve, tmp_path, loop_guard_hard_limit=2)
    try:
        await adapter.process_native_event(native_event(msg))
        event = queue.get_nowait()
        clock = [1000]
        adapter.loop_guard.clock = lambda: clock[0]
        path = tmp_path / "voice.wav"
        path.write_bytes(WAV)

        async def send_voice(thread, data, content_type, key, *, record_chunks, **kwargs):
            chunk = {"index": 0, "state": "submitting", "durationMs": 500}
            record_chunks([chunk])
            if change == "ended_before_accept":
                event._execution_active = False
            chunk["state"] = "accepted"
            record_chunks([chunk])
            await asyncio.sleep(0)
            if change == "ended":
                event._execution_active = False
            elif change == "recalled":
                adapter.state.recall(thread, msg["serverId"], msg["id"])
            elif change == "replay":
                clock[0] += 61
            record_chunks([chunk])
            return {"state": "accepted", "id": "voice-job"}

        monkeypatch.setattr(adapter.client, "send_voice", send_voice)
        with event_context(event):
            await adapter.send_by_session(
                event.session, MessageChain([Record.fromFileSystem(path)])
            )
        assert not adapter.loop_guard.blocked("peer")
        assert (
            adapter.state.db.execute("SELECT first_seen FROM loop_triggers").fetchone()[0] == 1000
        )
        if change == "ended_before_accept":
            adapter.loop_guard.outgoing("peer", "other", "", trigger=msg["id"])
            assert adapter.loop_guard.blocked("peer")
    finally:
        await adapter.terminate()


async def send_segments(adapter, origin, count):
    context = SimpleNamespace(
        platform_manager=SimpleNamespace(platform_insts=[adapter]),
        get_config=lambda **kwargs: {},
    )
    for i in range(count):
        assert await Context.send_message(context, origin, MessageChain([Plain(str(i))]))


async def test_context_segments_keep_separate_receipts(serve, tmp_path):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        db = adapter.state.db
        assert db.execute("SELECT COUNT(*) FROM loop_triggers").fetchone()[0] == 0
        await adapter.process_native_event(native_event(msg))
        event = queue.get_nowait()
        with event_context(event):
            await asyncio.create_task(send_segments(adapter, event.unified_msg_origin, 10))
        assert len(sent) == len({key for key, _ in sent}) == 10
        assert not adapter.loop_guard.blocked("peer")
        assert db.execute("SELECT COUNT(*) FROM loop_triggers").fetchone()[0] == 1
        assert (
            db.execute(
                "SELECT COUNT(*) FROM sends WHERE message_id IS NULL AND state='accepted'"
            ).fetchone()[0]
            == 10
        )
        assert adapter.state.message_status(msg["id"]) == "queued"
    finally:
        await adapter.terminate()


@pytest.mark.parametrize("rounds", [3, 8])
async def test_context_round_limits(serve, tmp_path, rounds):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        for i in range(rounds):
            msg.update(id=f"in-{i}", serverId=str(900 + i), body="hello" if rounds == 3 else str(i))
            await adapter.process_native_event(native_event(msg, str(i + 1)))
            event = queue.get_nowait()
            assert not adapter.loop_guard.blocked("peer")
            with event_context(event):
                await send_segments(adapter, event.unified_msg_origin, 1)
        assert len(sent) == rounds
        assert adapter.loop_guard.blocked("peer")
    finally:
        await adapter.terminate()


@pytest.mark.parametrize(
    "case",
    [
        "absent",
        "ended",
        "account",
        "self",
        "session",
        "adapter",
        "platform",
        "recalled",
        "server",
        "message",
        "thread",
    ],
)
async def test_context_fallback_counts_each_send(serve, tmp_path, case):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        await adapter.process_native_event(native_event(msg))
        event = queue.get_nowait()
        origin = event.unified_msg_origin
        target = "peer"
        if case == "absent":
            assert current_message_event.get() is None
            await send_segments(adapter, origin, 10)
        elif case == "ended":
            with event_context(event):
                task = asyncio.create_task(send_segments(adapter, origin, 10))
            await task
        else:
            raw = event.message_obj.raw_message
            if case == "account":
                raw["accountId"] = "other"
            elif case == "self":
                event.message_obj.self_id = "other"
            elif case == "session":
                target = "other"
                origin = origin.replace("|peer", "|other")
            elif case == "adapter":
                event.adapter = SimpleNamespace(native_config=adapter.native_config)
            elif case == "platform":
                event.platform_meta.id = "other"
            elif case == "recalled":
                adapter.state.recall("peer", msg["serverId"], msg["id"])
            elif case == "server":
                raw["serverId"] = "other"
            elif case == "message":
                raw["id"] = "other"
            elif case == "thread":
                raw["threadId"] = "other"
            with event_context(event):
                await send_segments(adapter, origin, 10)
        assert len(sent) == 8
        assert adapter.loop_guard.blocked(target)
    finally:
        await adapter.terminate()


async def test_adapter_adds_loop_table_to_existing_journal(serve, tmp_path):
    adapter, _, _, _ = await make_adapter(serve, tmp_path)
    config = adapter.config.copy()
    path = adapter.state.db.execute("PRAGMA database_list").fetchone()[2]
    await adapter.terminate()
    # Only the test fixture's temporary journal simulates a pre-upgrade database.
    db = sqlite3.connect(path)
    with db:
        db.execute("DROP TABLE loop_triggers")
        db.execute("UPDATE checkpoint SET cursor='42'")
        db.execute("INSERT INTO cooldowns VALUES ('a', 'peer', 4102444800)")
    db.close()
    reopened = type(adapter)(config, {}, asyncio.Queue(), state_dir=tmp_path)
    try:
        assert reopened.state.cursor == "42"
        assert reopened.loop_guard.blocked("peer")
        assert reopened.state.db.execute("SELECT COUNT(*) FROM loop_triggers").fetchone()[0] == 0
    finally:
        await reopened.terminate()


async def test_segmented_reply_counts_once(serve, tmp_path):
    adapter, queue, msg, sent = await make_adapter(serve, tmp_path)
    try:
        await adapter.process_native_event(native_event(msg))
        event = queue.get_nowait()
        for i in range(10):
            await event.send(MessageChain([Plain(str(i))]))
        assert len(sent) == 10
        assert not adapter.loop_guard.blocked("peer")
    finally:
        await adapter.terminate()


@pytest.fixture
def journal(tmp_path):
    state = module("state").StateStore(tmp_path / "guard.sqlite3")
    try:
        yield state
    finally:
        state.close()


def test_hard_limit_atomic_across_reopen(tmp_path):
    Store = module("state").StateStore
    Guard = module("loop_guard").LoopGuard
    path = tmp_path / "atomic.sqlite3"
    state = Store(path)
    try:
        guard = Guard(state, "a", clock=lambda: 1000, hard_limit=2)
        guard.outgoing("peer", "one", "")
        state.db.execute(
            "CREATE TEMP TRIGGER interrupt BEFORE INSERT ON cooldowns "
            "BEGIN SELECT RAISE(ABORT, 'cooldown interrupted'); END"
        )
        with pytest.raises(sqlite3.IntegrityError, match="cooldown interrupted"):
            guard.outgoing("peer", "two", "")
    finally:
        state.close()

    state = Store(path)
    try:
        guard = Guard(state, "a", clock=lambda: 1001, hard_limit=2)
        assert not guard.blocked("peer")
        assert state.db.execute("SELECT COUNT(*) FROM loop_triggers").fetchone()[0] == 1
        guard.outgoing("peer", "two", "")
    finally:
        state.close()

    state = Store(path)
    try:
        assert Guard(state, "a", clock=lambda: 1002).blocked("peer")
        assert state.db.execute("SELECT COUNT(*) FROM loop_triggers").fetchone()[0] == 0
    finally:
        state.close()


def test_distinct_rounds_and_isolation(journal):
    Guard = module("loop_guard").LoopGuard
    guard = Guard(journal, "a", clock=lambda: 1000)
    other = Guard(journal, "b", clock=lambda: 1000)
    for i in range(8):
        for j in range(4):
            guard.outgoing("peer", f"{i}-{j}", "reply", trigger=str(i))
            assert guard.blocked("peer") == (i == 7)
    assert not guard.blocked("other")
    assert not other.blocked("peer")
    other.outgoing("peer", "fresh", "reply", trigger="fresh")
    assert not other.blocked("peer")


@pytest.mark.parametrize("trigger", [None, ""])
def test_anonymous_sends_count_individually(journal, trigger):
    guard = module("loop_guard").LoopGuard(journal, "a", clock=lambda: 1000)
    for i in range(8):
        guard.outgoing("peer", str(i), "reply", trigger=trigger)
        assert guard.blocked("peer") == (i == 7)


def test_segments_do_not_interrupt_repeated_rounds(journal):
    guard = module("loop_guard").LoopGuard(journal, "a", clock=lambda: 1000)
    for i in range(3):
        guard.incoming("peer", str(i), "hello")
        for j in range(3):
            guard.outgoing("peer", f"{i}-{j}", "hi", trigger=str(i))
            assert guard.blocked("peer") == (i == 2)


def test_legacy_cooldown_and_first_seen_survive_reopen(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    db = sqlite3.connect(path)
    db.execute(
        "CREATE TABLE cooldowns (account TEXT NOT NULL, thread TEXT NOT NULL, "
        "until REAL NOT NULL, PRIMARY KEY(account, thread))"
    )
    db.execute("INSERT INTO cooldowns VALUES ('a', 'muted', 1200)")
    db.commit()
    db.close()
    Store = module("state").StateStore
    Guard = module("loop_guard").LoopGuard
    state = Store(path)
    try:
        guard = Guard(state, "a", clock=lambda: 1000)
        assert guard.blocked("muted")
        guard.outgoing("peer", "one", "hi", trigger="first")
    finally:
        state.close()
    state = Store(path)
    clock = [1059]
    try:
        guard = Guard(state, "a", clock=lambda: clock[0], hard_limit=3, cooldown=86400)
        guard.outgoing("peer", "two", "hi", trigger="first")
        guard.outgoing("peer", "three", "hi", trigger="second")
        assert not guard.blocked("peer")
        clock[0] = 1060
        guard.outgoing("peer", "four", "hi", trigger="third")
        assert not guard.blocked("peer")
        guard.outgoing("peer", "five", "hi", trigger="first")
        assert guard.blocked("peer")
        assert guard.blocked("muted")
        clock[0] = 1200
        assert not guard.blocked("muted")
    finally:
        state.close()


@pytest.mark.parametrize(
    "values, expected",
    [
        ((), (60, 8, 600)),
        ((" 15 ", "12", "90"), (15, 12, 90)),
        ((None, True, "oops"), (60, 8, 600)),
        ((0, -1, 1), (10, 2, 30)),
        ((3601, 101, 86401), (3600, 100, 86400)),
    ],
)
def test_guard_config(values, expected):
    config = module("config")
    keys = ("loop_guard_window_seconds", "loop_guard_hard_limit", "loop_guard_cooldown_seconds")
    data = {"server_url": "https://native.example", "account_id": "a", "token": "fake"}
    data.update(zip(keys, values))
    cfg = config.NativeConfig.from_dict(data)
    assert tuple(getattr(cfg, k) for k in keys) == expected
    assert tuple(config.DEFAULT_CONFIG[k] for k in keys) == (60, 8, 600)
    assert all(config.CONFIG_METADATA[k]["type"] == "int" for k in keys)


async def test_adapter_custom_guard(serve, tmp_path):
    adapter, _, _, _ = await make_adapter(
        serve,
        tmp_path,
        loop_guard_window_seconds="10",
        loop_guard_hard_limit="2",
        loop_guard_cooldown_seconds="30",
    )
    clock = [1000]
    guard = adapter.loop_guard
    guard.clock = lambda: clock[0]
    try:
        guard.outgoing("peer", "1", "hi")
        clock[0] += 10
        guard.outgoing("peer", "2", "hi")
        assert not guard.blocked("peer")
        guard.outgoing("peer", "3", "hi")
        assert guard.blocked("peer")
        clock[0] += 29
        assert guard.blocked("peer")
        clock[0] += 1
        assert not guard.blocked("peer")
    finally:
        await adapter.terminate()
