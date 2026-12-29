"""The state of Docker: does it run, which images are here, which run uses one, how much it needs, and do the settings fit to this state?

It changes nothing. Docker itself knows the state, and the Main MCP knows the runs.
"""

import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import CiId, DOCKERFILE, dockerfiles, load_ids, load_projects, load_tools_dir, projects_of_dockerfile, target_dockers_dir
from main_mcp.locks import main_client
from pipeline_runner import build_environment, docker_build

OLD_SECONDS = 40  # a report that is older does not count
HOST = "lnxdev.host"  # the label of the container that stays for the host tools, see scripts/setup_host_tools.sh
READY, MISSING, OTHER = "ready", "not here", "made from another Dockerfile"
STOPPED = "Docker is installed, but does not run: systemctl --user restart docker"
NOT_INSTALLED = "Docker is not installed: lnxdev-cli install docker"


@dataclass
class DockerImage:
    file: str  # in target_dockers
    kind: str  # "target": tools for a target board; "host": tools for the server itself
    version: str
    image: str
    state: str  # READY, MISSING, or OTHER; the next build gets or makes it, if it is not ready
    size_mb: int = 0
    projects: list[str] = field(default_factory=list)  # none: an older version that is only kept
    ci_ids: list[str] = field(default_factory=list)  # that are built in it
    programs: list[str] = field(default_factory=list)  # of the server that run in it


@dataclass
class DockerBuild:
    run_id: str
    image: str
    running: str  # for example "2 minutes"
    cpu_percent: float = 0  # 100 is one processor
    memory_mb: int = 0


@dataclass
class DockerContainers:
    running: int = 0  # all of them, also those that have nothing to do with this server
    builds: int = 0  # of these, for a build of a run
    host: int = 0  # of these, for the host tools: it always stays
    others: list[str] = field(default_factory=list)  # the other running ones: name and image
    stopped: int = 0  # they need only disk


@dataclass
class DockerStatus:
    runs: bool
    version: str = ""
    problem: str = ""
    containers: DockerContainers = field(default_factory=DockerContainers)  # how many run now
    builds: list[DockerBuild] = field(default_factory=list)  # at most docker_build.PLACES at a time; the next one waits
    last_builds: list[str] = field(default_factory=list)  # how long, and how much they needed at most; from the Docker MCP
    disk: str = ""  # what the images need, and how much could be freed
    settings: dict[str, str] = field(default_factory=dict)  # of Docker itself, such as its folder and the processors that it may use
    images: list[DockerImage] = field(default_factory=list)
    not_needed: list[str] = field(default_factory=list)  # images of this server that no project uses
    without_docker: dict[str, str] = field(default_factory=dict)  # for each CI_ID: "ready", or what is missing to build it when Docker does not run
    options: list[str] = field(default_factory=list)  # what the user can do when Docker does not run: the first is the best
    findings: list[str] = field(default_factory=list)  # settings that do not fit


def folder() -> Path | None:
    return target_dockers_dir() if load_projects().folder else None


def state() -> tuple[str, str]:
    """Return the version, or why Docker cannot be used."""
    try:
        done = docker_build.ask("version", "--format", "{{.Server.Version}}")
    except ToolError as exc:
        return "", NOT_INSTALLED if str(exc) == docker_build.MISSING else str(exc)
    return ("", STOPPED) if done.returncode else (done.stdout.strip(), "")


def read_containers() -> tuple[DockerContainers, list[DockerBuild]]:
    """Count the containers, also those that somebody else has started, and return the builds with the processors and the memory that they use."""
    count, found = DockerContainers(), {}
    names = ("{{.ID}}", "{{.State}}", f'{{{{.Label "{docker_build.RUN}"}}}}', f'{{{{.Label "{HOST}"}}}}', "{{.Image}}", "{{.RunningFor}}", "{{.Names}}")
    for line in docker_build.ask("container", "ls", "--all", "--format", "\t".join(names)).stdout.splitlines():
        if line.count("\t") != len(names) - 1:
            continue
        container, state, run, host, image, since, name = line.split("\t")
        if state != "running":
            count.stopped += state in ("exited", "dead")  # the others just start or end
            continue
        count.running += 1
        if run:
            count.builds += 1
            found[container] = DockerBuild(run, image, since.removesuffix(" ago"))
        elif host:
            count.host += 1
        else:
            count.others.append(f"{name}, {image}")
    if found:
        done = docker_build.ask("stats", "--no-stream", "--format", "{{.ID}}\t{{.CPUPerc}}\t{{.MemUsage}}", *found)
        for line in done.stdout.splitlines():  # without one that has ended meanwhile
            container, cpu, memory = [*line.split("\t"), "", ""][:3]
            if container in found:
                found[container].cpu_percent, found[container].memory_mb = _number(cpu), megabytes(memory.partition(" / ")[0])
    return count, list(found.values())


def describe_containers(found: DockerContainers) -> str:
    others = f" ({'; '.join(found.others)})" if found.others else ""
    return f"{found.running} running: {found.builds} for builds, {found.host} for host tools, {len(found.others)} others{others}; {found.stopped} stopped"


def _number(text: str) -> float:
    match = re.match(r"[\d.]+", text.strip())
    return float(match[0]) if match else 0


def megabytes(text: str) -> int:
    """Return for example 1536 for "1.5GiB"."""
    unit = text.strip().lstrip("0123456789.")
    return round(_number(text) * {"kB": 0.001, "KiB": 0.001, "MiB": 1.049, "GiB": 1073.7, "GB": 1000}.get(unit, 1 if unit == "MB" else 0))


def disk() -> str:
    """Return the size of all images. It takes some seconds with many of them."""
    for line in docker_build.ask("system", "df", "--format", "{{.Type}}\t{{.Size}}\t{{.Reclaimable}}").stdout.splitlines():
        kind, size, free = [*line.split("\t"), "", ""][:3]
        if kind == "Images":
            return f"images {size}, not in use now {free}"
    return ""


def settings() -> dict[str, str]:
    """Return the settings of Docker itself. They are changed in its own file, ~/.config/docker/daemon.json."""
    names = {"processors": "{{.NCPU}}", "memory": "{{.MemTotal}}", "folder": "{{.DockerRootDir}}", "storage": "{{.Driver}}", "rights": "{{.SecurityOptions}}"}
    values = docker_build.ask("info", "--format", "\t".join(names.values())).stdout.strip().split("\t")
    found = dict(zip(names, values, strict=False)) if len(values) == len(names) else {}
    if found:
        found["memory"] = f"{int(_number(found['memory'])) / 1e9:.1f} GB"
        found["rights"] = "of this account only" if "rootless" in found["rights"] else "of root"
    return found


def _host_programs() -> list[str]:
    """Return the programs of the server that run in Docker: they lead to mcp/tools/host-tool."""
    tools = load_tools_dir()
    return sorted(file.name for file in tools.iterdir() if file.is_symlink() and file.readlink().name == "host-tool") if tools and tools.is_dir() else []


def _images_here() -> dict[str, tuple[str, int]]:
    """Return each image that was made from a Dockerfile of a server like this one, with the checksum of this file and its size in MB."""
    names = docker_build.ask("image", "ls", "--filter", f"label={docker_build.LABEL}", "--format", "{{.Repository}}:{{.Tag}}").stdout.split()
    names = [name for name in dict.fromkeys(names) if "<none>" not in name]
    if not names:
        return {}
    done = docker_build.ask("image", "inspect", "--format", f'{{{{index .RepoTags 0}}}}\t{{{{index .Config.Labels "{docker_build.LABEL}"}}}}\t{{{{.Size}}}}', *names)
    rows = [line.split("\t") for line in done.stdout.splitlines()]
    return {name: (checksum, int(size) // 1_000_000) for name, checksum, size in (row for row in rows if len(row) == 3)}


def _without_docker(ci: CiId) -> str:
    """Can the server build it when Docker does not run?"""
    missing = [name for name in ci.environment.programs if not build_environment.find_program(name, ci.environment.installed)]
    return f"{', '.join(missing)} missing" if missing else READY


def _options(problem: str, lost: dict[str, CiId]) -> list[str]:
    """1. Docker again. 2. Only if somebody wants it: install what a CI_ID needs without Docker."""
    options = [problem.partition(": ")[2] or "systemctl --user restart docker"]
    esp32 = [name for name, ci in lost.items() if "idf.py" in ci.environment.programs]
    options += [f"lnxdev-cli install esp-idf-full, to build {', '.join(esp32)} without Docker"] if esp32 else []
    others = [name for name in lost if name not in esp32]
    return options + ([f"install the programs of {', '.join(others)}, and name their folder in target_tools/<PROJECT>.toml"] if others else [])


def describe_problem(status: DockerStatus) -> str:
    """Return the problem with the options, for the status of the Main MCP."""
    if not status.problem:
        return ""
    spare = [name for name, text in status.without_docker.items() if text == READY]
    text = f"{status.problem.partition(': ')[0]}. Built with the installed tools meanwhile: {', '.join(spare) or 'nothing'}."
    return " ".join([text, *(f"Option {number}: {option}." for number, option in enumerate(status.options, 1))])


def read_status() -> DockerStatus:
    version, problem = state()
    result, place = DockerStatus(not problem, version, problem), folder()
    ci_ids, _, wrong = load_ids()
    here = _images_here() if result.runs else {}
    if result.runs:
        result.containers, result.builds = read_containers()
        result.disk, result.settings = disk(), settings()
    files = dockerfiles(place) if place else []
    hosts = [file for file in files if file.name.startswith("Dockerfile.host.tools.")]
    newest = max(hosts, key=lambda file: [int(part) for part in DOCKERFILE.fullmatch(file.name)[1].split(".")], default=None)
    for file in files:
        try:
            image, projects = docker_build.image_of(file), projects_of_dockerfile(file)
        except ToolError as exc:
            result.findings.append(str(exc))
            continue
        used = [name for name, ci in ci_ids.items() if ci.environment.docker == file]
        checksum, size = here.get(image, ("", 0))
        ready = MISSING if not checksum else READY if checksum == docker_build.checksum_of(file) else OTHER
        result.images.append(DockerImage(file.name, file.name.split(".")[1], DOCKERFILE.fullmatch(file.name)[1], image, ready, size, projects, used, _host_programs() if file == newest else []))
        if ready == OTHER:
            result.findings.append(f"{image} was made from another {file.name}. The next build makes it again. A changed Dockerfile needs a higher version")
    if place:
        result.findings += [f"{file.name} is not used: its name must be Dockerfile.<host or target>.<name>.<version>" for file in sorted(place.glob("Dockerfile*")) if file not in files]
    result.findings += [f"{name}: {reason}" for name, reason in wrong.items() if "Dockerfile" in reason]
    result.not_needed = sorted(set(here) - {entry.image for entry in result.images if entry.projects or entry.programs})
    result.without_docker = {name: _without_docker(ci) for name, ci in ci_ids.items() if ci.environment.docker}
    if problem:
        lost = {name: text for name, text in result.without_docker.items() if text != READY}
        result.findings += [f"{name} cannot be built now: {text}" for name, text in lost.items()]
        result.options = _options(problem, {name: ci_ids[name] for name in lost})
    return result


def describe_use(build: DockerBuild) -> str:
    return f"{build.cpu_percent / 100:.1f} processors, {build.memory_mb / 1000:.1f} GB memory"


def reported(answer: dict) -> DockerStatus | None:
    """Return the last report of the Docker MCP, or None if there is no new one."""
    report = answer.get("docker") or {}
    if not report.get("status") or time.time() - report["time"] > OLD_SECONDS:
        return None
    try:
        status = report["status"]
        return DockerStatus(**status | {"containers": DockerContainers(**status["containers"]), "builds": [DockerBuild(**entry) for entry in status["builds"]], "images": [DockerImage(**entry) for entry in status["images"]]})
    except (KeyError, TypeError):  # another version, until the Main MCP is restarted
        return None


def last_builds() -> list[str]:
    """Return how long the last builds took, which only the Docker MCP has seen."""
    try:
        status = reported(main_client().request("jobs"))
    except ToolError:
        return []
    return status.last_builds if status else []


def as_text(status: DockerStatus) -> str:
    lines = [f"1. Docker, the default: {f'version {status.version} runs' if status.runs else status.problem}", ""]
    for kind, title in (("target", "Target: tools for the target boards"), ("host", "Host: tools for the server itself")):
        lines += [title]
        for entry in (entry for entry in status.images if entry.kind == kind):
            size = f", {entry.size_mb / 1000:.1f} GB" if entry.size_mb else ""
            lines += [f"  {entry.file:32} {entry.image}, {entry.state if status.runs else 'not known'}{size}"]
            used = f"programs: {', '.join(entry.programs)}" if entry.programs else f"projects: {', '.join(entry.projects) or 'none, only kept'}"
            lines += [f"  {'':32} {used}" + (f"; {', '.join(entry.ci_ids)}" if entry.ci_ids else "")]
        lines += [""]
    lines += [f"Containers now: {describe_containers(status.containers)}", ""] if status.runs else []
    lines += ["Builds now", *([f"  {build.run_id}, {build.image}, for {build.running}, {describe_use(build)}" for build in status.builds] or ["  none"]), ""]
    lines += ["Last builds", *[f"  {text}" for text in status.last_builds], ""] if status.last_builds else []
    lines += ["Use and settings of Docker", f"  {'disk':16} {status.disk}", *[f"  {name:16} {value}" for name, value in status.settings.items()], ""] if status.runs else []
    lines += ["2. Installed tools, the option when Docker does not run: target_tools", *[f"  {name:16} {'is built with the installed tools' if text == READY else 'cannot be built: ' + text}" for name, text in status.without_docker.items()], ""]
    if status.not_needed:
        lines += ["Not needed by a project: lnxdev-cli docker clean", *[f"  {name}" for name in status.not_needed], ""]
    return "\n".join([*lines, *(["To correct", *[f"  {text}" for text in status.findings]] if status.findings else ["The settings fit."])])
