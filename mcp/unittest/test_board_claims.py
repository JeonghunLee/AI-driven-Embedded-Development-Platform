import os
import subprocess
import sys

import pytest

from main_mcp import locks, main_mcp


def test_ended_process_counts_as_gone_before_its_parent_has_noticed():
    process = subprocess.Popen([sys.executable, "-c", ""])
    os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT)  # ended, but still in /proc
    assert main_mcp.process_start(process.pid) is None
    process.wait()
    assert main_mcp.process_start(os.getpid())


def test_disconnected_process_keeps_its_board(tmp_path, monkeypatch):
    starts = {1: "first", 2: "second"}
    monkeypatch.setattr(main_mcp, "process_start", starts.get)
    (tmp_path / main_mcp.STATE).parent.mkdir(exist_ok=True)
    registry = main_mcp.Registry(tmp_path)
    connection = object()
    entry = {
        "resource": "board",
        "agent": "first",
        "purpose": "test",
        "since": "2026-01-01T00:00:00+00:00",
        "expires_at": "2026-01-01T00:01:00+00:00",
    }
    assert registry.hello(connection, "first", 1, [])["ok"]
    assert registry.claim("first", 1, entry)["ok"]
    registry.goodbye(connection, "first")

    assert main_mcp.Registry(tmp_path).owner("board") == "first"
    assert not registry.claim("second", 2, entry)["ok"]
    reconnected = object()
    assert registry.hello(reconnected, "first", 1, [entry]) == {"ok": True, "lost": []}
    registry.goodbye(reconnected, "first")

    starts[1] = "reused"
    assert registry.claim("second", 2, entry)["ok"]


@pytest.fixture
def client(tmp_path, monkeypatch):
    client = locks.MainClient(tmp_path / "main.sock")
    monkeypatch.setattr(locks, "main_client", lambda: client)
    monkeypatch.setattr(locks, "hardware_of", lambda _: [])
    monkeypatch.setattr(locks, "unregistered_user", lambda _: "")
    monkeypatch.setattr(client, "_watching", True)
    return client


def test_two_managers_cannot_hold_the_same_board(client, monkeypatch):
    monkeypatch.setattr(client, "_ask", lambda *_: {"ok": True})
    first = locks.LockManager(lambda _: None)
    second = locks.LockManager(lambda _: None)
    job = object()
    first.acquire("board", "first", "job", 60, job=job)
    try:
        with pytest.raises(locks.DeviceBusy, match="locked by first"):
            second.acquire("board", "second", "job", 60, job=object())
        with pytest.raises(locks.DeviceBusy, match="locked by first"):
            second.acquire("board", "second", "agent", 60)
        first.acquire("board", "first", "agent", 60)
        first.release("board")
        assert first.held("board")
    finally:
        first.release_job("board", job)
    second.acquire("board", "second", "agent", 60)
    second.release("board")


def test_failed_device_check_releases_the_claim(client, monkeypatch):
    actions = []

    def ask(message, wait_seconds=locks.CONNECT_SECONDS):
        actions.append(message["action"])
        return {"ok": True}

    def check(name):
        assert client.has(name)
        raise locks.ToolError("device check failed")

    monkeypatch.setattr(client, "_ask", ask)
    monkeypatch.setattr(locks, "unregistered_user", check)
    manager = locks.LockManager(lambda _: None)
    with pytest.raises(locks.ToolError, match="device check failed"):
        manager.acquire("board", "first", "test", 60)

    assert actions == ["claim", "release"]
    assert not client.has("board")
    assert not manager.held("board")
