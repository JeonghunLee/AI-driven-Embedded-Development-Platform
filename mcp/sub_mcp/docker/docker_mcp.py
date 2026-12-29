"""The Docker MCP: watches Docker all the time and reports it to the Main MCP, which starts this process together with itself.

It only looks: a run builds in its container itself, and lnxdev-cli docker changes the images. Its log.txt has every change and every build.
"""

import os
import sys
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.locks import MainClient
from main_mcp.process_name import show_sub_mcp
from main_mcp.request_queue import follow_log
from sub_mcp.docker import docker_status
from sub_mcp.docker.docker_status import DockerBuild, DockerContainers, DockerStatus

LOOK_SECONDS = 5  # at the builds
CHECK_SECONDS = 60  # of the images, the disk, and the settings
BETWEEN_STEPS = 15  # each step of a build has its own container, so a build has ended only after this time without one
MOST_BUILDS = 5
STUCK_SECONDS = 180  # without a finished look


@dataclass
class _Seen:
    image: str
    first: float
    last: float
    processors: float = 0
    memory_mb: int = 0


@dataclass
class Watch:
    """What was seen, and what has changed since then."""

    status: DockerStatus | None = None
    last_builds: list[str] = field(default_factory=list)
    _seen: dict[str, _Seen] = field(default_factory=dict)
    _checked: float = -CHECK_SECONDS

    def look(self, now: float) -> DockerStatus:
        version, problem = docker_status.state()
        if self.status is None or bool(problem) == self.status.runs or now - self._checked >= CHECK_SECONDS:
            before, self.status, self._checked = self.status, docker_status.read_status(), now
            self._tell(before, self.status)
        else:
            self.status.containers = DockerContainers() if problem else docker_status.containers()
            self.status.builds = [] if problem else docker_status.builds()
        self._follow(self.status.builds, now)
        self.status.last_builds = list(self.last_builds)
        return self.status

    def _tell(self, before: DockerStatus | None, status: DockerStatus) -> None:
        if before is None or before.runs != status.runs:
            _log(f"Docker {status.version} runs" if status.runs else docker_status.describe_problem(status))
        for text in status.findings:
            if before is None or text not in before.findings:
                _log(text)

    def _follow(self, builds: list[DockerBuild], now: float) -> None:
        for build in builds:
            seen = self._seen.setdefault(build.run_id, _Seen(build.image, now, now))
            seen.last, seen.image = now, build.image
            seen.processors, seen.memory_mb = max(seen.processors, build.cpu_percent / 100), max(seen.memory_mb, build.memory_mb)
        for run in [run for run, seen in self._seen.items() if now - seen.last >= BETWEEN_STEPS]:
            seen = self._seen.pop(run)
            text = f"{run}, {seen.image}: about {round(seen.last - seen.first + LOOK_SECONDS)} s, up to {seen.processors:.1f} processors and {seen.memory_mb / 1000:.1f} GB memory"
            self.last_builds = [*self.last_builds, text][-MOST_BUILDS:]
            _log(text)


def _log(text: str) -> None:
    print(f"{datetime.now().astimezone().isoformat(timespec='seconds')} {text}", file=sys.stderr, flush=True)


def main() -> int:
    client, watch = MainClient(Path(sys.argv[1])), Watch()

    def wait_for_the_end() -> None:
        sys.stdin.buffer.read()
        os._exit(0)

    report: dict = {"status": {}, "time": time.time()}

    def look() -> None:
        while True:
            try:
                report.update(status=asdict(watch.look(time.monotonic())), time=time.time())
            except ToolError as exc:  # for example a mistake in devices.toml
                _log(str(exc))
                report["time"] = time.time() if not report["status"] else report["time"]
            time.sleep(LOOK_SECONDS)

    show_sub_mcp()
    threading.Thread(target=wait_for_the_end, daemon=True).start()
    thread = threading.Thread(target=look, daemon=True)
    thread.start()
    while thread.is_alive() and time.time() - report["time"] < STUCK_SECONDS:
        try:
            client.request("docker", **report)  # also its sign of life
        except ToolError as exc:
            _log(str(exc))
        time.sleep(1)
        follow_log()
    _log("Docker does not answer, so this process ends and is started again.")
    os._exit(1)


if __name__ == "__main__":
    sys.exit(main())
