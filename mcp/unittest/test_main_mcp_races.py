import struct
import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from main_mcp.locks import Holder, LockManager, _Held
from main_mcp.main_mcp import SOCKET, Registry, SubMcps, _Handler


@pytest.fixture
def entry():
    return {"id": "request", "requested": 0, "priority": "normal", "limit": None,
            "body": {"action": "test"}, "by_priority": False, "parallel": 1}


def test_disconnect_finishes_before_reconnect(tmp_path, monkeypatch, entry):
    (tmp_path / SOCKET).parent.mkdir(exist_ok=True)
    registry = Registry(tmp_path)
    sub_mcps = SubMcps(tmp_path, registry)
    queue = sub_mcps.local_llm.queue
    queue.submit("client", entry | {"id": "old"})

    handler = _Handler.__new__(_Handler)
    handler.server = SimpleNamespace(registry=registry, sub_mcps=sub_mcps)
    handler.request = Mock()
    handler.request.getsockopt.return_value = struct.pack("3i", 1, 0, 0)
    handler.rfile = BytesIO(b'{"action": "hello", "client": "client", "claims": []}\n')
    handler.wfile = BytesIO()

    cleanup_started = threading.Event()
    finish_cleanup = threading.Event()
    reconnect_started = threading.Event()
    cleanup = sub_mcps.client_is_gone

    def pause_cleanup(client):
        cleanup_started.set()
        assert finish_cleanup.wait(5)
        cleanup(client)

    def reconnect():
        reconnect_started.set()
        assert registry.hello(object(), "client", 1, [])["ok"]
        assert queue.submit("client", entry)["ok"]

    monkeypatch.setattr(sub_mcps, "client_is_gone", pause_cleanup)
    with ThreadPoolExecutor(max_workers=2) as threads:
        old = threads.submit(handler.handle)
        try:
            assert cleanup_started.wait(5)
            new = threads.submit(reconnect)
            assert reconnect_started.wait(5)
            with pytest.raises(TimeoutError):
                new.result(timeout=0.1)
        finally:
            finish_cleanup.set()
        old.result(timeout=5)
        new.result(timeout=5)

    assert queue.response("client", "old")["state"] == "unknown"
    assert queue.response("client", entry["id"])["state"] == "waiting"


def test_dead_worker_cannot_take(tmp_path, monkeypatch, entry):
    sub_mcps = SubMcps(tmp_path, Registry(tmp_path))
    worker = sub_mcps.local_llm.process
    old = Mock(pid=123)
    old.poll.return_value = None
    monkeypatch.setattr(worker, "_process", old)
    queue, process = sub_mcps.of_process(old.pid)
    assert queue.submit("client", entry)["ok"]

    old.poll.return_value = 1
    assert queue.take(0, process) == {"ok": True, "request": None, "cancelled": []}
    queue.start_again()
    new = Mock(pid=124)
    new.poll.return_value = None
    monkeypatch.setattr(worker, "_process", new)

    assert queue.take(0, process) == {"ok": True, "request": None, "cancelled": []}
    assert queue.response("client", entry["id"])["state"] == "waiting"
    queue, process = sub_mcps.of_process(new.pid)
    assert queue.take(0, process)["request"] == {"id": entry["id"], "body": entry["body"]}


@pytest.mark.parametrize("method", ["progress", "output"])
def test_report_while_lock_expires(method):
    locks = LockManager(lambda _: None)
    name = "board"
    client = Mock()
    holder = Holder("agent", "job", "", "")
    locks._held[name] = _Held(holder, threading.Timer(60, lambda: None), None)
    locks._clients[name] = client
    report = getattr(locks, method)
    send = getattr(client, method)

    report(name, "working")
    send.assert_called_once_with(name, "working")

    class Expiring(dict):
        def __contains__(self, key):
            held = super().__contains__(key)
            locks.release(key)
            return held

    locks._held = Expiring(locks._held)
    report(name, "expired")
    send.assert_called_once_with(name, "working")
    client.release.assert_called_once_with(name)
