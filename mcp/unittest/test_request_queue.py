"""The request and response queue in the Main MCP, and the Local LLM MCP as a process of its own."""

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from main_mcp.config import ToolError, load_local_llm_config
from main_mcp.locks import MainClient, main_client
from main_mcp import request_queue
from main_mcp.request_queue import RequestQueue, SubMcpProcess
from sub_mcp.local_llm.local_llm import run_task
from sub_mcp.local_llm.work_queue import ticket


@pytest.fixture
def ollama(tmp_path, monkeypatch):
    """A fake Ollama. A task with a number takes so many seconds. Returns the tasks, and those that were cut off."""
    seen, cut_off = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            prompt = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"][-1]["content"]
            task = prompt.splitlines()[0].removeprefix("Task: ")
            seen.append(task)
            end = time.monotonic() + float(task.split()[-1])
            self.connection.setblocking(False)
            while time.monotonic() < end:
                try:
                    if not self.connection.recv(1, socket.MSG_PEEK):
                        cut_off.append(task)
                        return
                except BlockingIOError:
                    pass
                time.sleep(0.02)
            self.connection.setblocking(True)
            data = json.dumps({"message": {"content": "the answer"}, "done_reason": "stop"}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config = tmp_path / "target_boards.toml"
    config.write_text(
        f'lock_dir = "{tmp_path}"\n[local_llm]\nurl = "http://127.0.0.1:{server.server_port}"\nmodel = "small"\n'
    )
    monkeypatch.setenv("LNXDEV_MCP_CONFIG", str(config))
    yield seen, cut_off
    server.shutdown()
    server.server_close()


def ask(task):
    config = load_local_llm_config()
    with ticket(config, "test", task) as job:
        return run_task(job, config, config.model, task, [("text", "x")]).answers[0].answer


def in_background(task):
    answers = []

    def run():
        try:
            answers.append(ask(task))
        except ToolError as exc:
            answers.append(str(exc))

    thread = threading.Thread(target=run)
    thread.start()
    return thread, answers


def eventually(check, seconds=15):
    deadline = time.monotonic() + seconds
    while not check():
        assert time.monotonic() < deadline
        time.sleep(0.02)


def test_the_local_llm_mcp_is_started_again(main_mcp, ollama):
    seen, _ = ollama
    assert main_mcp.sub_mcps.local_llm.process._process is None  # not before the first request
    assert ask("first 0") == "the answer"
    first = main_mcp.sub_mcps.local_llm.process._process.pid
    thread, answers = in_background("second 1")
    eventually(lambda: "second 1" in seen)
    os.kill(first, signal.SIGKILL)
    thread.join(20)
    assert answers == ["the answer"] and seen == ["first 0", "second 1", "second 1"]
    assert main_mcp.sub_mcps.local_llm.process._process.pid != first


def test_a_request_that_stops_it_twice_is_given_up(main_mcp, ollama):
    seen, _ = ollama
    thread, answers = in_background("bad 20")
    for times in (1, 2):
        eventually(lambda: len(seen) == times)
        os.kill(main_mcp.sub_mcps.local_llm.process._process.pid, signal.SIGKILL)
    thread.join(20)
    assert "(attempt 2)" in answers[0]
    assert ask("next 0") == "the answer"


def test_a_local_llm_mcp_that_hangs_is_started_again(main_mcp, ollama, monkeypatch):
    seen, _ = ollama
    assert ask("first 0") == "the answer"
    first = main_mcp.sub_mcps.local_llm.process._process.pid
    os.kill(first, signal.SIGSTOP)
    main_mcp.sub_mcps.local_llm.process._last_sign -= 10
    assert main_mcp.sub_mcps.local_llm.process.state()["state"] == "silent"  # shown before it is started again
    main_mcp.sub_mcps.local_llm.process._last_sign -= 50
    assert ask("second 0") == "the answer"
    assert main_mcp.sub_mcps.local_llm.process._process.pid != first
    assert main_mcp.sub_mcps.local_llm.process.state()["restarts"] == 1


def test_requests_of_an_agent_that_is_gone_are_stopped(main_mcp, ollama):
    seen, cut_off = ollama
    code = (
        "from main_mcp.config import load_local_llm_config as load\n"
        "from sub_mcp.local_llm.local_llm import run_task\n"
        "from sub_mcp.local_llm.work_queue import ticket\n"
        "with ticket(load(), 'gone', 'x') as job: run_task(job, load(), 'small', 'long 30', [('text', 'x')])\n"
    )
    process = subprocess.Popen([sys.executable, "-c", code])
    eventually(lambda: seen == ["long 30"])
    process.kill()
    process.wait()
    start = time.monotonic()
    assert ask("next 0") == "the answer"
    assert time.monotonic() - start < 10 and cut_off == ["long 30"]


def test_a_restart_of_the_main_mcp_loses_no_request(main_mcp, ollama):
    seen, _ = ollama
    main_mcp.server_close()  # this test needs one that can be killed
    main_mcp.shutdown()

    def serve():
        command = [sys.executable, "-m", "main_mcp.main_mcp", "serve"]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)
        assert "is running" in process.stdout.readline()
        return process

    first = serve()
    running, answers = in_background("running 1")
    eventually(lambda: seen == ["running 1"])
    waiting, more = in_background("waiting 0")
    time.sleep(0.3)
    first.kill()
    first.communicate()
    second = serve()
    try:
        running.join(20)
        waiting.join(20)
        assert answers == more == ["the answer"]
        assert seen == ["running 1", "running 1", "waiting 0"]  # in the order of the requests
    finally:
        second.terminate()
        second.communicate(timeout=10)


def test_only_the_sub_mcp_takes_requests(main_mcp, ollama):
    assert ask("first 0") == "the answer"
    for message in ({"action": "take", "seconds": 0}, {"action": "respond", "id": "x", "response": {}}):
        fields = {name: value for name, value in message.items() if name != "action"}
        with pytest.raises(ToolError, match="only a Sub MCP"):
            main_client().request(message["action"], **fields)


def entry(name, requested, **changes):
    settings = {"priority": "normal", "limit": None, "by_priority": False, "parallel": 1}
    return {"id": name, "requested": requested, "body": {"n": name}, **settings, **changes}


def test_a_sub_mcp_that_ended_gets_no_request():
    queue, taken = RequestQueue(), []
    old = threading.Thread(target=lambda: taken.append(queue.take(1)))  # its connection still waits
    old.start()
    time.sleep(0.2)
    queue.start_again()
    queue.submit("a", entry("new", 1))
    old.join()
    assert taken[0]["request"] is None
    assert queue.take(0)["request"]["id"] == "new"


def test_order_places_and_limit():
    queue = RequestQueue()
    assert queue.submit("a", entry("place", 1, body=None))["ok"]
    queue.submit("a", entry("late", 3))
    queue.submit("b", entry("early", 2))
    assert queue.submit("b", entry("too many", 4, limit=3)) == {"ok": False, "waiting": 3}
    assert queue.take(0)["request"]["id"] == "early"  # a place without input does not hold up the others
    assert queue.take(0)["request"] is None  # one at a time
    queue.submit("a", entry("place", 1))
    queue.respond("early", {"answers": []})
    assert queue.response("a", "early")["state"] == "unknown"  # it belongs to someone else
    assert queue.response("b", "early")["response"] == {"answers": []}
    assert queue.take(0)["request"]["id"] == "place"
    queue.forget("a")
    assert queue.waiting()["waiting"] == 0 and queue.take(0)["cancelled"] == ["place"]
    queue.respond("place", {})
    queue.submit("b", entry("low", 5, by_priority=True, priority="low"))
    queue.submit("b", entry("high", 6, by_priority=True, priority="high"))
    assert queue.take(0)["request"]["id"] == "high"


@pytest.fixture
def sub_mcp(tmp_path, monkeypatch):
    """Start a program in place of a Sub MCP."""
    started = []

    def start(text):
        (tmp_path / "pretended.py").write_text(text)
        environment = {**os.environ, "PYTHONPATH": f"{tmp_path}:{Path(request_queue.__file__).parents[1]}"}
        process = SubMcpProcess("pretended", [str(tmp_path)], RequestQueue(attempts=1), tmp_path / "folder")
        process.start(environment)
        started.append(process)
        return process

    yield start
    for process in started:
        process.close()


def until(condition):
    end = time.monotonic() + 20
    while not (found := condition()):
        assert time.monotonic() < end
        time.sleep(0.05)
    return found


def test_a_long_log_is_moved_while_the_sub_mcp_runs(sub_mcp, tmp_path, monkeypatch):
    monkeypatch.setattr(request_queue, "LOG_BYTES", 1000)
    process = sub_mcp(  # it writes all the time, also while its log gets another name, and looks for the new one only sometimes
        "import sys\nfrom main_mcp.request_queue import follow_log\n"
        "for number in range(60000):\n    print('line', number, file=sys.stderr, flush=True)\n    if number % 500 == 0: follow_log()\n"
        "follow_log()\nprint('last', file=sys.stderr, flush=True)\nsys.stdin.readline()"
    )
    log, old = tmp_path / "folder" / "log.txt", tmp_path / "folder" / "log.old.txt"
    until(lambda: "line 999\n" in log.read_text())
    process.limit_log()
    until(lambda: log.exists() and log.read_text().endswith("last\n"))
    lines = (old.read_text() + log.read_text()).splitlines()
    assert lines[1:] == [f"line {number}" for number in range(60000)] + ["last"]  # none is missing, and none is there twice
    assert old.stat().st_size > 1000 and log.stat().st_mode & 0o777 == 0o600
    assert process.state()["state"] == "running" and process.state()["restarts"] == 0


def test_nothing_of_a_sub_mcp_that_hangs_stays(sub_mcp, tmp_path, monkeypatch):
    """Also what a step has started. But OpenOCD finishes what it writes, and other processes are not touched."""
    (tmp_path / "openocd").write_text(f"#!{sys.executable}\nimport time\ntime.sleep(61)\n")  # the process gets the name of the file
    (tmp_path / "openocd").chmod(0o755)
    process = sub_mcp(
        "import os, signal, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "folder = Path(sys.argv[1])\n"
        "if not (folder / 'pids').exists():\n"
        "    shell = subprocess.Popen(['bash', '-c', 'sleep 60 & echo $!; wait'], stdout=subprocess.PIPE, text=True, start_new_session=True)\n"
        "    openocd = subprocess.Popen([folder / 'openocd'])\n"
        "    (folder / 'new').write_text(f'{shell.pid} {shell.stdout.readline().strip()} {openocd.pid}')\n"
        "    (folder / 'new').rename(folder / 'pids')\n"
        "    os.kill(os.getpid(), signal.SIGSTOP)\n"
        "sys.stdin.readline()\n"
    )
    shell, child, openocd = (int(pid) for pid in until(lambda: (tmp_path / "pids").exists() and (tmp_path / "pids").read_text()).split())
    other = subprocess.Popen(["sleep", "62"])

    def runs(pid):
        try:  # it can end between the two looks
            return bool(request_queue._process(pid)) and "Z" not in Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2]
        except OSError:
            return False

    try:
        assert runs(shell) and runs(child) and runs(openocd)
        time.sleep(0.2)
        monkeypatch.setattr(request_queue, "SILENT_SECONDS", 0)
        process.check()
        until(lambda: not runs(shell) and not runs(child))
        assert runs(openocd) and runs(other.pid) and process.state()["restarts"] == 1
    finally:
        for pid in (openocd, other.pid):
            os.kill(pid, 9)
        other.wait()


@pytest.mark.parametrize(("attempts", "state"), [(1, "unknown"), (2, "waiting")])
def test_a_request_that_was_sent_again(attempts, state):
    """The Main MCP before may have started it. Only the local LLM may answer twice."""
    queue = RequestQueue(attempts)
    assert queue.submit("a", entry("flash", 1), again=True)["ok"] and queue.response("a", "flash")["state"] == state
    queue.submit("a", entry("new", 2))
    queue.submit("a", entry("new", 2), again=True)  # the same Main MCP knows it
    assert queue.response("a", "new")["state"] == "waiting"


def test_a_client_tells_what_the_main_mcp_can_have_got(tmp_path):
    """The first Main MCP ends after it got a request, the second one while nobody asks."""
    server, seen, ended = socket.socket(socket.AF_UNIX), [], threading.Semaphore(0)
    server.bind(str(tmp_path / "s"))
    server.listen()

    def main_mcp():
        for answers, takes_one_more in ((1, True), (3, False), (2, False)):  # hello is the first one each time
            connection, _ = server.accept()
            with connection, connection.makefile("rb") as lines:
                for _ in range(answers):
                    seen.append(json.loads(lines.readline()))
                    connection.sendall(b'{"ok": true, "lost": []}\n')
                if takes_one_more:
                    seen.append(json.loads(lines.readline()))
            ended.release()

    threading.Thread(target=main_mcp, daemon=True).start()
    client = MainClient(tmp_path / "s")
    client.request("submit", n=1)
    client.request("submit", n=2)
    assert ended.acquire(timeout=10) and ended.acquire(timeout=10)
    client.request("submit", n=3)
    sent = [(message["n"], message.get("again", False)) for message in seen if message["action"] == "submit"]
    assert sent == [(1, False), (1, True), (2, False), (3, False)]
    server.close()
