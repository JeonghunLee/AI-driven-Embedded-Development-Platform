"""lnxdev-cli docker: the images that build the projects.

  status                   does Docker run, its images and versions, who builds, what it needs, and what does not fit; the default
  build [FILE]             get or make the image of a Dockerfile; without FILE, those that a project needs
  use PROJECT FILE         build a project in another image or an older version; FILE "none": with the installed tools
  new FILE VERSION         the next version of a Dockerfile, such as "new target.arm 1.1": a copy to change; the old one stays
  clean                    delete the images here that no project needs; they stay on Docker Hub

FILE is a name such as target.arm.1.0, with or without "Dockerfile." in front.
"""

import argparse
import re
import sys
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import DOCKERFILE, dockerfiles, load_projects, projects_of_dockerfile
from main_mcp.locks import main_client
from main_mcp.process_name import program
from pipeline_runner import docker_build
from sub_mcp.docker import docker_status

NONE = "none"


def _folder() -> Path:
    if not (place := docker_status.folder()):
        raise ToolError("This server has no target_projects in [folders] of server.toml, so it has no target_dockers.")
    return place


def find_file(name: str) -> Path:
    file = _folder() / f"Dockerfile.{name.removeprefix('Dockerfile.')}"
    if file not in dockerfiles(_folder()):
        raise ToolError(f"There is no {file.name}. There are: {', '.join(file.name for file in dockerfiles(_folder()))}")
    return file


def _write_projects(file: Path, projects: list[str]) -> None:
    text = file.read_bytes().decode("utf-8")
    line = f"# projects: {', '.join(projects)}".rstrip()
    text = re.sub(r"^# *projects:[^\r\n]*", lambda _: line, text, count=1, flags=re.MULTILINE) if re.search(r"^# *projects:", text, re.MULTILINE) else text.replace("\n", f"\n{line}\n", 1)
    new = file.with_name(f".{file.name}.new")
    new.write_bytes(text.encode("utf-8"))
    new.replace(file)


def use(project: str, name: str) -> str:
    """Let a project be built in another image. Nothing is built, and the image itself does not change."""
    folder = load_projects().folder
    if not folder or not re.fullmatch(r"[\w.-]+", project) or not (folder / project).is_dir():
        raise ToolError(f"There is no project {project} in target_projects.")
    wanted = None if name == NONE else find_file(name)
    if wanted and not re.match("Dockerfile.target.", wanted.name):
        raise ToolError(f"{wanted.name} is for the server itself. A project needs a Dockerfile.target.<name>.<version>.")
    path = folder / project
    for claim in main_client().status():
        if claim.resource.startswith("project/") and (used := Path(claim.resource.removeprefix("project/").partition("#")[0])) and (used == path or used.is_relative_to(path)):
            raise ToolError(f"{project} is in use by {claim.agent}, {claim.purpose}, RUN_ID {claim.run_id or '-'}. Try again when it has ended.")
    before = [file for file in dockerfiles(_folder()) if project in projects_of_dockerfile(file)]
    for file in before:
        if file != wanted:
            _write_projects(file, [other for other in projects_of_dockerfile(file) if other != project])
    if wanted and wanted not in before:
        _write_projects(wanted, [*projects_of_dockerfile(wanted), project])
    was = " and ".join(file.name for file in before if file != wanted) or ("the same" if before else "the installed tools")
    now = f"in {docker_build.image_of(wanted)}, from {wanted.name}" if wanted else "with the installed tools of the server"
    return f"{project} is now built {now}. Before: {was}."


def make_version(name: str, version: str) -> Path:
    """Copy a Dockerfile to a new version. The projects stay in the old one until somebody moves them."""
    name = name.removeprefix("Dockerfile.")
    versions = [file for file in dockerfiles(_folder()) if file.name.removesuffix(f".{DOCKERFILE.fullmatch(file.name)[1]}") == f"Dockerfile.{name}"]
    old = max(versions, key=lambda file: [int(part) for part in DOCKERFILE.fullmatch(file.name)[1].split(".")]) if versions else find_file(name)
    if not re.fullmatch(r"\d+(\.\d+)*", version):
        raise ToolError(f"{version!r} is no version. It must look like 1.1.")
    before = DOCKERFILE.fullmatch(old.name)[1]
    new = old.with_name(f"{old.name.removesuffix(before)}{version}")
    if new.exists():
        raise ToolError(f"{new.name} exists already. A version never changes.")
    image = docker_build.image_of(old)
    text = old.read_bytes().replace(f"{image}".encode(), f"{image.removesuffix(before)}{version}".encode(), 1)
    new.write_bytes(text)
    _write_projects(new, [])
    return new


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-cli docker"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", nargs="?", default="status", choices=("status", "build", "use", "new", "clean"))
    parser.add_argument("names", nargs="*", metavar="NAME")
    arguments = parser.parse_args()
    action, names = arguments.action, arguments.names
    if len(names) not in {"build": (0, 1), "use": (2,), "new": (2,)}.get(action, (0,)):
        parser.error({"build": "build [FILE]", "use": "use PROJECT FILE", "new": "new FILE VERSION"}.get(action, f"{action} has no names"))
    try:
        if action == "use":
            print(use(*names))
        elif action == "new":
            new = make_version(*names)
            print(f"{new}\nChange it, then: lnxdev-cli docker build {new.name.removeprefix('Dockerfile.')}, and lnxdev-cli docker use <PROJECT> with it")
        elif action == "build":
            files = [find_file(names[0])] if names else [file for file in dockerfiles(_folder()) if projects_of_dockerfile(file)]
            for file in files:
                print(f"{file.name} ...", flush=True)
                print(f"{docker_build.prepare(file)} is ready", flush=True)
        else:
            status = docker_status.read_status()
            if action == "status":
                status.last_builds = docker_status.last_builds()
                print(docker_status.as_text(status))
                return 1 if status.problem or status.findings else 0
            if status.problem:
                raise ToolError(status.problem)
            for name in status.not_needed:
                done = docker_build.ask("image", "rm", name)
                print(f"{name}: {'deleted here' if not done.returncode else done.stdout.strip()}")
            if not status.not_needed:
                print("Every image here is needed.")
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
