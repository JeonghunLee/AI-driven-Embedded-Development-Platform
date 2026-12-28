"""Put the sources of the target boards, ~/workspace/target_projects/<NAME>, into Git. Each one is a repository of its own.

  lnxdev-cli project state [NAME]            is it in Git, who commits, and where is it pushed? Without NAME: all of them
  lnxdev-cli project init [NAME]             make a Git repository of the files that are there; nothing goes to GitHub
  lnxdev-cli project clone ADDRESS [NAME]    get another source from GitHub; NAME is that of the repository, if it is not given

The name and the e-mail address are only set for this project. Everybody can read them in a public repository.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.config import PATCH_FOLDER, Projects, load_projects, target_tools_dir
from main_mcp.process_name import program, show_command
from sub_mcp.cli.service import in_use

WRONG, IN_USE = 1, 2
ADDRESS = re.compile(r"(git@|https://|ssh://)[\w.@:/~+-]+")  # no option, no local path, and no transport that runs a command
NAME = re.compile(r"[A-Za-z0-9][\w.-]{0,63}", re.ASCII)
IGNORED = "*.o\n*.elf\n*.bin\n*.map\nbuild/\n"


def _git(folder: Path, *arguments: str, show: bool = False) -> str | None:
    """Return the output, or None after a failure. With show, the user sees it instead."""
    process = subprocess.run(["git", "-C", str(folder), *arguments], stdout=None if show else subprocess.PIPE, stderr=None if show else subprocess.DEVNULL, text=True)
    return None if process.returncode else (process.stdout or "").strip()


def is_repository(folder: Path) -> bool:
    """Tell whether the folder itself is a repository: one around it does not count."""
    return (folder / ".git").exists()


def state(folder: Path) -> str:
    if not is_repository(folder):
        return f"{folder} is not in Git.\n  To make a repository of its files:  lnxdev-cli project init {folder.name}\n  To get your source from GitHub:     lnxdev-cli project clone <address>"
    changed = (_git(folder, "status", "--porcelain") or "").splitlines()
    rows = [
        ("Commit", _git(folder, "log", "-1", "--format=%h %s") or "none yet"),
        ("Branch", _git(folder, "branch", "--show-current") or "none"),
        ("Not committed", f"{len(changed)} files" if changed else "nothing"),
        ("Commits as", f"{_git(folder, 'config', 'user.name') or 'no name'} <{_git(folder, 'config', 'user.email') or 'no address'}>"),
        ("GitHub", re.sub(r"//[^/@]*@", "//", _git(folder, "remote", "get-url", "origin") or "") or "nowhere: it is only on this server"),
    ]
    return "\n".join([f"{folder} is in Git.", *(f"  {name:<14} {value}" for name, value in rows)])


def _ask_who(folder: Path) -> None:
    """Ask for the name and address of the commits if Git does not know them."""
    for setting, text in (("user.name", "Your name in the commits"), ("user.email", "Your e-mail address in the commits")):
        if _git(folder, "config", setting):
            continue
        if not sys.stdin.isatty():
            raise ToolError(f"Git does not know your {setting}. Start this command in a terminal, or set it: git -C {folder} config {setting} <value>")
        print(f"{text}: ", end="", flush=True)
        if not (value := sys.stdin.readline().strip()):
            raise ToolError("Nothing was entered. Start the command again.")
        _git(folder, "config", setting, value)


def init(folder: Path) -> str:
    if is_repository(folder) and _git(folder, "rev-parse", "HEAD"):
        raise ToolError(f"{folder} is in Git already. Nothing was changed.")
    if not folder.is_dir() or not any(folder.iterdir()):
        raise ToolError(f"{folder} has no files yet.")
    if not is_repository(folder) and _git(folder, "init", "--quiet", "--initial-branch=main") is None:
        raise ToolError(f"Git cannot make a repository in {folder}.")
    _ask_who(folder)
    if not (ignore := folder / ".gitignore").exists():  # otherwise each build would look like a change of the source
        ignore.write_text(IGNORED, encoding="utf-8")
        print("Wrote .gitignore, so that Git leaves out the results of builds.")
    if _git(folder, "add", "--all") is None or _git(folder, "commit", "--quiet", "-m", "chore: first commit") is None:
        raise ToolError(f"Git cannot commit the files. Look at them with: git -C {folder} status")
    return state(folder)


def clone(folder: Path, address: str) -> str:
    if not ADDRESS.fullmatch(address):
        raise ToolError("The address must begin with git@, ssh://, or https://, such as git@github.com:OWNER/REPOSITORY.git.")
    if re.match(r"https://[^/]*@", address):
        raise ToolError("Do not put a password or token into the address: Git would store it. Use an SSH key.")
    if is_repository(folder):
        raise ToolError(f"{folder} is in Git already. Move it away yourself if you want another source there.")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".clone-", dir=folder.parent) as place:  # so a failure changes nothing
        new = Path(place) / "new"
        if _git(folder.parent, "clone", "--", address, str(new), show=True) is None:
            raise ToolError("Not cloned, and nothing was changed. If GitHub has refused the key, see Server to GitHub in the manual.")
        if folder.exists() and any(folder.iterdir()):
            old = folder.with_name(f"{folder.name}-before-{datetime.now():%Y%m%d-%H%M%S}")
            folder.rename(old)
            print(f"The files that were there are in {old}.")
        elif folder.exists():
            folder.rmdir()
        new.rename(folder)
    _ask_who(folder)
    return state(folder)


def new_folder(projects: Projects, address: str, name: str) -> Path:
    """Return where a clone goes: a new folder in target_projects, or, in older settings, the only project."""
    if not projects.folder:
        if name:
            raise ToolError("The settings of this server have only one project. For several, set target_projects in [folders] of server.toml.")
        return projects.find()
    name = name or address.rstrip("/").rpartition("/")[2].rpartition(":")[2].removesuffix(".git")
    if not NAME.fullmatch(name) or name == PATCH_FOLDER:
        raise ToolError(f"{name!r} cannot be the name of a project. {PATCH_FOLDER} has the patches of all projects.")
    if (folder := projects.folder / name).exists() and any(folder.iterdir()):
        raise ToolError(f"{folder} is there already. Give another name: lnxdev-cli project clone {address} <NAME>")
    return folder


def compiler_file(name: str) -> str:
    """Make the file for the cross compilers of a new project, and return what to do with it."""
    if not (folder := target_tools_dir()):
        return ""
    file = folder / f"{name}.toml"
    if not file.exists():
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text(f"# Cross compilers of the project target_projects/{name}: a name, and the folder with its programs.\n"
                        '# gcc-arm = "/opt/gcc-arm-14.2/bin"     # anywhere: the whole path\n# gcc-riscv = "gcc-riscv-13/bin"       # in target_tools\n', encoding="utf-8")  # fmt: skip
    return f"Its cross compiler: write the path into {file}"


def main() -> int:
    parser = argparse.ArgumentParser(prog=program("lnxdev-cli project"), description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("state", help="is it in Git, who commits, and where is it pushed?").add_argument("name", nargs="?", default="", metavar="NAME", help="folder in target_projects (default: all of them)")
    actions.add_parser("init", help="make a Git repository of the files that are there").add_argument("name", nargs="?", default="", metavar="NAME", help="folder in target_projects (default: project in server.toml)")
    command = actions.add_parser("clone", help="get another source from GitHub")
    command.add_argument("address", metavar="ADDRESS", help="such as git@github.com:OWNER/REPOSITORY.git")
    command.add_argument("name", nargs="?", default="", metavar="NAME", help="folder in target_projects (default: name of the repository)")
    arguments = parser.parse_args()
    show_command()
    try:
        projects = load_projects()
        if not projects.folder and not projects.default:
            raise ToolError("The settings of the server name no project: target_projects and project in [folders] of server.toml.")
        if arguments.action != "state" and (users := in_use()):
            print("IN USE BY ANOTHER JOB: nothing was changed\n  " + "\n  ".join(users) + "\nTry it again when these have ended.", file=sys.stderr)
            return IN_USE
        if arguments.action == "state":
            names = [arguments.name] if arguments.name else projects.names
            print("\n\n".join(state(projects.find(name)) for name in names) or f"There is no project in {projects.folder}.")
        elif arguments.action == "init":
            print(init(projects.find(arguments.name)))
        else:
            folder = new_folder(projects, arguments.address, arguments.name)
            print(clone(folder, arguments.address))
            if projects.folder and folder != projects.default:
                print(f'To build it, give a CI_ID in ci_cd_ids.toml: directory = "{{target_projects}}/{folder.name}"')
            if projects.folder and (text := compiler_file(folder.name)):
                print(text)
        return 0
    except (ToolError, OSError) as exc:
        print(exc, file=sys.stderr)
        return WRONG


if __name__ == "__main__":
    sys.exit(main())
