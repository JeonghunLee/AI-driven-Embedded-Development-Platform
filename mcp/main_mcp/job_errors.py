"""What is missing for a job, before it starts: a pipeline, a CI_ID, a CD_ID, or a test names everything that it uses, so nobody has to wait for its failure."""

import re
import time
from dataclasses import dataclass, field
from fnmatch import fnmatchcase

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.channels import MISSING, NEW, Channel, all_channels
from main_mcp.config import CiId, PipelineConfig, known_tests, load_config, load_ids, why_not
from main_mcp.main_mcp import Claim
from main_mcp.mcp_status import missing_of
from pipeline_runner import build_environment, docker_build

USB_SECONDS = 5  # a board that has just been reset can be away from the USB for a moment


@dataclass
class Known:
    """What the server has now, asked once for all jobs."""

    channels: list[Channel] = field(default_factory=lambda: all_channels(load_config().devices))
    ci_ids: dict[str, CiId] = field(default_factory=lambda: load_ids()[0])
    builds: dict[str, str] = field(default_factory=dict)  # of each CI_ID that was asked: why it cannot be built, or ""
    docker: bool | None = None
    claims: list[Claim] | None = None

    def in_use(self, channels: list[str]) -> list[str]:
        """Return which of these channels of a CD_ID, a CT_ID, or a pipeline are in use now, each with who has it. The job would wait for them."""
        if self.claims is None:
            from main_mcp.locks import main_client

            try:
                self.claims = main_client().status()
            except ToolError:  # a list is also useful without it; a job does not start then
                self.claims = []
        users = {name: f"RUN_ID {claim.run_id}" if claim.run_id else f"{claim.agent}: {claim.purpose}" for claim in self.claims for name in claim.hardware()}
        return [f"{name}, used by {users[name]}" for name in channels if name in users]

    def error_of_build(self, ci_id: str) -> str:
        if ci_id not in self.builds:
            self.builds[ci_id] = self._look_at_build(self.ci_ids[ci_id]) if ci_id in self.ci_ids else ""  # a wrong name is told by the step itself
        return self.builds[ci_id]

    def _look_at_build(self, ci: CiId) -> str:
        if ci.environment.docker:
            self.docker = docker_build.runs() if self.docker is None else self.docker
            if self.docker:
                return ""  # the image can still be made or loaded
        tools = ci.environment.installed if ci.environment.docker else ci.environment.tools
        missing = [name for name in ci.environment.programs if not build_environment.find_program(name, tools)]
        return f"{ci.ci_id}: {', '.join(missing)} not installed." + (f" {docker_build.MISSING}" if ci.environment.docker else "") if missing else ""


def error_of_device(name: str, known: Known) -> str:
    """Return which channel of a board or an instrument is missing, and why, or ""."""
    entry = load_config().devices.get(name)
    if entry is None:
        return f"{name} is not in the settings"
    channels = [one.name() for one in known.channels if one.device == name and one.phase == MISSING]
    text = missing_of(entry)
    if channels:
        return f"{', '.join(channels)} missing: {text or 'Is the cable connected?'}"
    return f"{name}: {text}" if text else ""


def errors_of_tests(config: PipelineConfig, script: str) -> list[str]:
    """Return why a step with hil has no test that fits the board. Without this, a pipeline would flash the board first, and fail afterwards."""
    arrays = [f"${{{name}[@]}}" for name in re.findall(r"^\s*(\w+)=\(.*mode hil\b", script, re.MULTILINE)]
    errors = []
    if not known_tests():  # a server without the tests: the step itself tells it
        return errors
    for line in script.splitlines():
        ids = re.findall(r"(?<![\w-])CT-(?:\*-[A-Z][A-Z0-9]*-\*|[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-(?:\d{3}|\*))", line)
        if ids and ("mode hil" in line or any(array in line for array in arrays)):
            tests = [name for one in ids for name in (known_tests() if "*" in one else [one]) if fnmatchcase(name, one)]
            found = {name: why_not(name, config.board, config.uses) for name in tests}
            if all(found.values()):  # also without any test
                errors.append(f"{', '.join(ids)} cannot run: {next(iter(found.values()), 'there is no such test')}")
    return list(dict.fromkeys(errors))


def errors_of(config: PipelineConfig, known: Known | None = None) -> list[str]:
    """Return everything that is missing for a job. Empty: it can start."""
    from sub_mcp.boards.devices import other_devices  # it needs the status

    known = known or Known()
    try:
        names = [*([config.device] if config.device else []), *other_devices(config)]
    except ToolError as exc:  # a board or an instrument that this server does not have
        return [str(exc)]
    script = re.sub(r"^\s*#.*$", "", config.script, flags=re.MULTILINE)
    builds = [name for name in known.ci_ids if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", script)]
    try:
        tests = errors_of_tests(config, script)
    except ToolError:  # a server without the tests
        tests = []
    return [text for text in (*tests, *(known.error_of_build(name) for name in builds), *(error_of_device(name, known) for name in names)) if text]


def new_channels(config: PipelineConfig) -> list[str]:
    """Return the channels of a job that a Sub MCP is just taking, because they were registered or connected again a moment ago."""
    from main_mcp.locks import main_client
    from sub_mcp.boards.devices import channels_of

    channels = (main_client().request("jobs").get("monitor") or {}).get("channels") or []
    return sorted({one["id"] for one in channels if one["phase"] == NEW} & set(channels_of(config)))


def require_everything(config: PipelineConfig) -> None:
    """Refuse a job at once if something is missing for it, with the reason. Only before its first run: a cable that is lost later is a result."""
    end = time.monotonic() + USB_SECONDS
    while errors := errors_of(config):
        if time.monotonic() > end or not any(" missing: " in text for text in errors):
            raise ToolError(f"error: {config.variables.get('TEST_ID') or config.name} cannot start. Reason: {'; '.join(errors)}")
        time.sleep(0.5)
    while time.monotonic() < end and new_channels(config):
        time.sleep(0.5)
