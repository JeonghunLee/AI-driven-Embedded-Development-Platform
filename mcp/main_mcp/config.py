"""Device, pipeline, and local LLM configuration. It is read again for every tool call."""

import copy
import functools
import json
import os
import re
import shlex
import shutil
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field, fields, replace
from fnmatch import fnmatchcase
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

from main_mcp.board_channels import (
    NEEDS,
    NO_BOARD,
    bare,
    boards_for,
    check_changes,
    check_test,
    file_of,
    names_of_board,
    names_of_equipment,
    with_equipments,
)
from main_mcp.former_names import BOARDS as FORMER_BOARDS, PIPELINES
from pipeline_runner.step import parse

BOARDS, OLD_BOARDS = "target_boards.toml", "devices.toml"  # the file of the boards, and its name until 0.25.2
DEFAULT_PATH = Path("~/.config/lnxdev-mcp") / BOARDS
DEFAULT_LOCK_DIR = Path("~/workspace/mcp")
LINUX = "qemu-arm64-linux"
TARGETS = ("qemu-mps2-an385", "qemu-esp32", LINUX)
STAGES = ("build", "deploy", "test", "check")
REPORTS = ("local-llm", "db-branch", "html", "docx")  # where a pipeline can also report; the result folder and the Main MCP always get the result
COMMON = "pipeline_runner.toml"  # in pipelines_dir: settings for all pipelines
MOST_SETTINGS_VERSIONS = 5
IDS = "ci_cd_ids.toml"  # in pipelines_dir: every CI_ID and CD_ID
HW_IDS = "hw_ids.toml"  # next to it: every version of a hardware design
COMMON_SETTINGS = {"directory", "tools", "report", "timeout_seconds", "sec_run_interval"}
GITHUB_TOOLSETS = ("issues", "pull_requests")
EQUIPMENT_FILES = "test_equipments.*.toml"  # beside the file of the boards, one for each kind; until 0.25.2 with "pytest." in front
FIXTURE_MODES = ("mock", "hil")
TEST_ID = re.compile(r"(CT|DV)-(\*|\*-[A-Z][A-Z0-9]*-\*|[A-Z0-9]+(?:-[A-Z][A-Z0-9]*)?-(\d{3}|\*))")  # CT_ID: a test of a board, DV_ID (Design Verification): of a design. The group has one word or two, such as JTAG-PROFILE; CT-*-PROFILE-* has all profilers through an interface or an instrument


def id_name(tests: Iterable[str]) -> str:
    """Return how tests are called, for the head of a table."""
    kinds = {test[:2] for test in tests}
    return "DV_ID" if kinds == {"DV"} else "CT_ID or DV_ID" if "DV" in kinds else "CT_ID"


def short_name(tests: Iterable[str]) -> str:
    """Return the title of a table of tests: CT, DV, or both."""
    return id_name(tests).replace("_ID", "").replace(" or ", " and ")


CI_ID = re.compile(r"CI-[A-Z0-9]+-\d{3}")
CD_ID = re.compile(r"CD-[A-Z0-9]+-\d{3}")
HW_ID = re.compile(r"HW-[A-Z0-9]+(?:-[A-Z0-9]+)*-\d{3}")  # the number is the version of the design
BUILD = re.compile(r"[0-9a-f]{7,40}(\+[0-9a-f]{4})?|build-[0-9a-f]{8}")  # the name of a kept build: its commit, and "+" with uncommitted changes
FLASH_METHODS = ("openocd", "esptool", "qemu", "copy")  # esptool: an ESP32 through its serial port; copy: a board with Linux gets files, and nothing is flashed
ESPTOOL_CHIPS = ("esp32", "esp32s2", "esp32s3")  # those with the processor Xtensa
VARIABLE = re.compile(r"[A-Z_][A-Z0-9_]*")
SECRET = re.compile(r"TOKEN|PASSWORD|PASSWD|SECRET|CREDENTIAL|(?:^|_)KEY")  # variables are kept with the build, which many can read
TEST_GROUP = re.compile(r"[a-z][a-z0-9-]*")
PROFILERS = ("perf", "memcheck", "helgrind", "massif", "callgrind", "gprof", "uftrace", "strace", "ltrace", "gdb", "time", "vmstat", "pidstat", "iostat", "tcpdump", "usbmon", "ftrace", "bpftrace", "lttng")
POWER = ("cycle", "on", "off", "measure")
GDB_ADDRESS = re.compile(r"[A-Za-z0-9.-]+:[0-9]{1,5}")  # GDB would run "| command" as a program
SSH_HOST = re.compile(r"(?:[A-Za-z0-9_][\w.-]*@)?[A-Za-z0-9][\w.-]*")  # ssh would read "-o..." as an option
DEVICE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
FOLDER = re.compile(r"\{([A-Za-z0-9_-]+)\}")  # the name of an entry in [folders]


@dataclass
class DeviceEntry:
    description: str
    target: str | None  # how to flash and reset the device, or None if that is not supported
    serial: str | None  # path of the serial port
    baudrate: int
    gdb: str | None  # host:port of a GDB server such as OpenOCD
    openocd: str | None = None  # path of an OpenOCD configuration; the server starts OpenOCD itself
    esptool: str | None = None  # one of ESPTOOL_CHIPS; flash and reset go through the serial port, without a debug probe
    scpi: str | None = None  # host:port or serial port of an instrument
    ssh: str | None = None  # user@host of the Linux on the board; keys and ports come from ~/.ssh/config
    console: str = ""  # "linux": a shell of Linux is open on the serial port, so the kernel can be asked there
    console_login: dict[str, str] = field(default_factory=dict)  # "user" and "password_file", if the console asks for a login
    digilent: str | None = None  # "auto" or the serial number of a Digilent device
    usb_id: str | None = None  # "vendor:product" of an instrument, to see if it is connected
    serial_number: str | None = None  # needed only if several instruments have the same usb_id
    board: str = ""  # the product that an instrument is built into or connected to
    channels: dict[str, list[str]] = field(default_factory=dict)  # of an FTDI chip, and what each one can do
    input_only_pins: dict[str, str] = field(default_factory=dict)  # never use these pins as outputs, and why
    query: str = ""  # what an instrument with scpi measures, such as "MEAS:VOLT:DC?"
    logic2: str | None = None  # host:port of the automation server in the Saleae program Logic 2
    sample_rate: int = 10_000_000  # of a Saleae capture, digital
    analog_sample_rate: int = 625_000
    capture_seconds: float = 1.0
    limits: dict[str, dict[str, float]] = field(default_factory=dict)  # "min" and "max" of what the bench measures on a board
    drive: dict[str, list[int]] = field(default_factory=dict)  # levels that a Digilent gives to pins of a board, one after another
    allow_outputs: bool = False  # tests may drive the pins and supplies of this instrument
    ci_ids: tuple[str, ...] = ()  # the builds for a board
    cd_ids: tuple[str, ...] = ()  # what brings them onto it
    hw_ids: tuple[str, ...] = ()  # the designs in a board, each with its version: the PCB, modules, and the logic of an FPGA
    equipments: list[str] = field(default_factory=list)  # instruments that a board is connected through; locked with it
    power: "PowerConfig | None" = None  # what switches the power of a board
    names: tuple[str, ...] = ()  # its channels without the USB ID, those of a board with the changes of its instruments
    add_channels: tuple[str, ...] = ()  # of an instrument, as they are in its file, with {usb}
    only_ct: tuple[str, ...] = ()  # the only tests that the firmware on the board can do
    file: str = ""  # of an instrument, such as "test_equipments.ft2232.toml"
    mock: bool = False  # a simulated instrument of a virtual board
    usb_port: str | None = None  # place of an instrument on the USB, such as "1-3", if several have the same usb_id and no serial_number


@dataclass
class PowerConfig:
    supply: str  # a device with scpi
    channel: int | None
    max_current: float  # in ampere; above it, pipelines switch the output off


@dataclass
class DeviceConfig:
    lock_dir: Path
    devices: dict[str, DeviceEntry]
    no_board: DeviceEntry = field(default_factory=lambda: DeviceEntry("", None, None, 115200, None))  # [target.NoBoard]: the instruments of tests without a board


@dataclass
class DbBranchConfig:
    repository: str  # owner/name
    server: str  # the folder of this server, which everyone can see
    site: str  # address of the MkDocs site that shows the results; empty without one
    publish_details: bool  # also logs, error lines, and the summary
    former_names: list[str] = field(default_factory=list)  # names that this server had before, so that the site joins their results
    settings_versions: int = 3  # so many versions of the settings files are kept on the branch, with the newest


@dataclass
class LocalLlmConfig:
    url: str
    model: str
    context_tokens: int
    timeout_seconds: int
    parallel_jobs: int
    queue: str  # "fifo" or "priority"
    queue_limit: int  # with this many waiting jobs, agents do the work themselves
    think: bool
    output_dir: str  # the only directory that the model's files are written to; empty to refuse them


@dataclass
class PipelineStep:
    """Runs a command, or else tests the device: power, a command on its console or through SSH, GDB, profiling, or UART text."""

    name: str
    command: list[str]
    gdb: list[str]
    profile_seconds: float
    send: str
    expect: str
    timeout_seconds: float
    uart_command: list[str]  # runs in the shell on the serial console of the board
    ssh_command: list[str]  # runs on the board through SSH, once the login works
    power: str  # "cycle", "on", "off", or "measure"
    off_seconds: float  # how long the power stays off in a cycle
    values: dict[str, dict[str, float]]  # limits "min" and "max" of numbers in the output
    uses: list[str]  # instruments that a command uses; the run locks them
    profiler: str = ""  # one of PROFILERS, which runs the command; "bpftrace=FILE.bt" with an own eBPF program
    sec_pause_in_run: float = 0  # the runner waits this long before the step
    measure: str = ""  # an instrument that measures; the run locks it
    channels: list[str] = field(default_factory=list)  # of this instrument, such as "1" or "D0"
    spi: str = ""  # an instrument that sends on SPI; the run locks it
    i2c: str = ""  # the same on I2C
    address: str = ""  # of the I2C device, such as "0x68"
    read: int = 0  # bytes to read on I2C
    hertz: float = 100_000  # of the clock of SPI and I2C

    @property
    def instrument(self) -> str:
        return self.measure or self.spi or self.i2c


def has_connection(entry: DeviceEntry) -> bool:
    """Return whether the server can work with this board itself, and not only measure with it."""
    return bool(entry.target or entry.serial or entry.gdb or entry.openocd or entry.power or entry.ssh)


def is_board(entry: DeviceEntry) -> bool:
    """An entry without a connection to a board is an instrument. A board can also be used only as an instrument, such as an ESP32-S3 that is the Wi-Fi sniffer."""
    return has_connection(entry) or bool(entry.equipments)


PAUSES = {"sec_pause_in_run", "msec_pause_in_run"}  # the pause before a step, in seconds or in milliseconds; only one of them
OLD_PAUSE = "pause_seconds"  # name of sec_pause_in_run until 0.20.0; settings on a server can still have it
MOST_INTERVAL = 600  # seconds between two runs, in which the board can stay locked


@dataclass
class PipelineConfig:
    name: str
    directory: Path  # {worktree} in it is replaced for each run
    device: str | None
    firmware: str | None  # flashed after the deploy steps
    build: list[PipelineStep]
    deploy: list[PipelineStep]
    test: list[PipelineStep]
    check: list[PipelineStep]  # only after a failure on the device, to find its cause
    report: list[str] = field(default_factory=list)  # some of REPORTS
    script: str = ""  # the text of <name>.sh, whose steps are known only when it runs, instead of the four stages
    uses: list[str] = field(default_factory=list)  # instruments that the script uses; the run locks them
    timeout_seconds: float = 3600  # of the whole script
    uses_hil: dict[str, list[str]] = field(default_factory=dict)  # instruments of a CT_ID or group, used only in hil mode
    test_groups: dict[str, list[str]] = field(default_factory=dict)  # own names for several tests
    variables: dict[str, str] = field(default_factory=dict)  # the folders and the search path of the tools, for the script
    boards: list[str] = field(default_factory=list)  # other boards that the same firmware and steps are meant for
    sec_run_interval: float = 0  # between two runs, unless the one who starts them says something else
    needs: dict[str, dict[str, list[str]]] = field(default_factory=dict)  # of tests.toml: what each CT_ID needs with hil
    board_id: str = ""  # of a test, also when no board is reserved: with mock, or NO_BOARD
    kind: str = "pipeline"  # or "test": only tests of mcp/pytest, a single job that also uses the runner; "CI" or "CD": one ID

    @property
    def board(self) -> str:
        """The BOARD_ID that every run has: its board, or NoBoard."""
        return self.board_id or self.device or NO_BOARD


@dataclass
class Environment:
    """What a CI_ID builds with. It is checked before the build, and kept with it."""

    toolchain: str = ""  # its name, for people
    programs: dict[str, str] = field(default_factory=dict)  # what the version must contain; "" for any
    variables: dict[str, str] = field(default_factory=dict)  # environment variables for the steps
    tools: list[Path] = field(default_factory=list)  # searched for programs first
    docker: Path | None = None  # the Dockerfile in target_dockers whose image has all programs
    installed: list[Path] = field(default_factory=list)  # the cross compilers of the project, when Docker does not run
    note: str = ""  # why it does not build in Docker, although a Dockerfile names the project


@dataclass
class FlashSettings:
    """How a CD_ID writes. It is compared with the board and with the build before anything is written."""

    method: str = ""  # one of FLASH_METHODS; empty: what the board has
    chip: str = ""  # that the build must be for, such as "esp32"
    config: str = ""  # name of the OpenOCD file of the board
    speed_khz: int = 0  # of JTAG while it writes; 0: that of the OpenOCD file


@dataclass
class CiId:
    """Builds and verifies a source. A passed build is kept for CD."""

    ci_id: str
    description: str
    directory: Path
    steps: list[tuple[str, dict]]  # names, and settings as in a TOML file
    firmware: str | None  # path in directory
    keep: list[str]  # other files that CD needs
    environment: Environment = field(default_factory=Environment)
    build_folder: str = ""  # the only folder in directory that its steps write into, so other CI_IDs of this source can be built at the same time


@dataclass
class CdId:
    """Brings the build of a CI_ID onto a board."""

    cd_id: str
    description: str
    ci_id: str
    board: str
    steps: list[tuple[str, dict]]  # after the flash
    flash: FlashSettings = field(default_factory=FlashSettings)


@dataclass
class IssuesConfig:
    repository: str
    pipelines: list[str]  # the only ones that labels can start
    repeat: int
    most_repeats: int  # that a label repeat:<number> can ask for
    worktree: str
    publish_details: bool  # post error lines and the summary, not only the counts
    hil: bool  # whether an issue can start tests with real hardware


def config_path() -> Path:
    """Return the file of the boards. A server that still has only the old name keeps working."""
    path = Path(os.environ.get("LNXDEV_MCP_CONFIG", DEFAULT_PATH)).expanduser()
    other = path.with_name({BOARDS: OLD_BOARDS, OLD_BOARDS: BOARDS}.get(path.name, path.name))
    return other if other.exists() and not path.exists() else path


@functools.lru_cache(maxsize=64)
def _parsed(text: str) -> dict:
    return tomllib.loads(text)


def _read_file(path: Path) -> dict:
    """Read a file again for each call, so that a change needs no restart. The same text is not parsed again: a list of all jobs reads each file hundreds of times."""
    try:
        return copy.deepcopy(_parsed(path.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        raise ToolError(f"Cannot read configuration {path}: {exc}") from exc


SERVER_KEYS = {
    "lock_dir", "result_dir", "artifacts_dir", "pipelines_dir", "folders", "local_llm", "patches", "monitor", "github", "issues", "db_branch",
    "pipelines", "target", "devices", "limits",
}  # fmt: skip


def _read_config(server: bool = False) -> tuple[Path, dict]:
    """Return target_boards.toml together with server.toml from the same directory, which may be missing.

    The path is for messages: that of server.toml for its settings.
    """
    path = config_path()
    if not path.exists():
        raise ToolError(f"No configuration at {path}. See mcp/configs/target_boards.toml.")
    data = _read_file(path)
    settings = path.resolve().with_name("server.toml")
    if not settings.exists():
        return path, data
    other = _read_file(settings)
    if unknown := other.keys() - SERVER_KEYS:  # a wrong name for result_dir would delete all results
        raise ToolError(f"Unknown setting in {settings}: {', '.join(sorted(unknown))}.")
    if twice := data.keys() & other.keys():
        raise ToolError(f"{', '.join(sorted(twice))} is both in {path} and in {settings}.")
    return settings if server else path, data | other


def _read_equipment(devices: Path) -> dict[str, tuple[Path, dict]]:
    """Return the instruments and their files. There is one file for each kind, in the directory of target_boards.toml."""
    found: dict[str, tuple[Path, dict]] = {}
    for path in sorted([*devices.resolve().parent.glob(EQUIPMENT_FILES), *devices.resolve().parent.glob(f"pytest.{EQUIPMENT_FILES}")]):
        data = _read_file(path)
        entries = data.get("equipment", {})
        if data.keys() - {"equipment"} or not isinstance(entries, dict) or not all(isinstance(e, dict) for e in entries.values()):
            raise ToolError(f"{path} can only have a table [equipment.<name>] for each instrument.")
        for name, entry in entries.items():
            if name in found:
                raise ToolError(f"{name} is both in {found[name][0]} and in {path}.")
            found[name] = path, entry
    return found


def _load_folders(path: Path, data: dict) -> dict[str, str]:
    """Return the paths in [folders]. Each one may use those above it."""
    entries = data.get("folders", {})
    if not isinstance(entries, dict):
        raise ToolError(f"[folders] in {path} must be a table.")
    folders: dict[str, str] = {}
    for name, value in entries.items():
        if not FOLDER.fullmatch(f"{{{name}}}") or name == "worktree":
            raise ToolError(f"Invalid name {name!r} in [folders] in {path}.")
        value = _expand(value, folders, f"{name} of [folders] in {path}")
        if not isinstance(value, str) or not Path(value).expanduser().is_absolute():
            raise ToolError(f"{name} of [folders] in {path} must be an absolute path.")
        folders[name] = value
    if "workspace" in folders:  # settings from before these folders: the pipelines of the repository use their names
        for name in ("target_projects", "target_tools"):
            folders.setdefault(name, f"{folders['workspace']}/{name}")
    if "target_projects" in folders:
        folders.setdefault("target_dockers", str(Path(folders["target_projects"]).with_name("target_dockers")))
    return folders


def _expand(value: object, folders: dict[str, str], where: str) -> object:
    """Replace {name} by the folder with this name. {worktree} stays, because each run replaces it."""

    def folder(match: re.Match) -> str:
        if match[1] == "worktree":
            return match[0]
        if match[1] not in folders:
            raise ToolError(f"{where} uses {match[0]}, which is not in [folders]. Known: {', '.join(folders) or 'none'}.")
        return folders[match[1]]

    return FOLDER.sub(folder, value) if isinstance(value, str) else value


def _expand_command(command: list[str], folders: dict[str, str]) -> list[str]:
    """Replace the names of folders in a command. Other text in braces stays, because it can be part of a script."""

    def folder(match: re.Match) -> str:
        return str(Path(folders[match[1]]).expanduser()) if match[1] in folders else match[0]

    return [FOLDER.sub(folder, item) for item in command]


def has_local_llm() -> bool:
    return "local_llm" in _read_config()[1]


def load_local_llm_config() -> LocalLlmConfig:
    path, data = _read_config(server=True)
    entry = data.get("local_llm")
    if not isinstance(entry, dict):
        raise ToolError(f"No [local_llm] table in {path}. See mcp/configs/server.toml.")
    defaults = {
        "url": "http://127.0.0.1:11434",
        "model": "",
        "context_tokens": 8192,
        "timeout_seconds": 300,
        "parallel_jobs": 1,
        "queue": "fifo",
        "queue_limit": 3,
        "think": False,
        "output_dir": "",
    }
    if unknown := entry.keys() - defaults.keys():
        raise ToolError(f"Unknown [local_llm] setting in {path}: {', '.join(sorted(unknown))}.")
    for name, default in defaults.items():
        if type(entry.get(name, default)) is not type(default):
            raise ToolError(f"{name} of [local_llm] in {path} must be of type {type(default).__name__}.")
    config = LocalLlmConfig(**{**defaults, **entry})
    config.output_dir = _expand(config.output_dir, _load_folders(path, data), f"output_dir of [local_llm] in {path}")
    config.url = config.url.rstrip("/")
    if config.queue not in ("fifo", "priority"):
        raise ToolError(f'queue of [local_llm] in {path} must be "fifo" or "priority".')
    if config.output_dir and not Path(config.output_dir).expanduser().is_absolute():
        raise ToolError(f"output_dir of [local_llm] in {path} must be an absolute path.")
    if not re.fullmatch(r"https?://[^\s/?#]+", config.url):
        raise ToolError(f"url of [local_llm] in {path} must look like http://127.0.0.1:11434.")
    if not config.model:
        raise ToolError(f"[local_llm] in {path} needs a model, such as qwen3.5:4b.")
    if config.context_tokens < 1024 or config.timeout_seconds < 1 or config.parallel_jobs < 1 or config.queue_limit < 1:
        raise ToolError(
            f"[local_llm] in {path} needs context_tokens >= 1024, timeout_seconds >= 1, parallel_jobs >= 1, "
            "and queue_limit >= 1."
        )
    return config


def load_result_dir() -> Path | None:
    """Return where pipelines keep their results, or None to delete them with the connection."""
    path, data = _read_config(server=True)
    if "artifacts_dir" in data:
        raise ToolError(f"artifacts_dir in {path} is now called result_dir.")
    return _directory("result_dir", path, data)


def _directory(key: str, path: Path, data: dict) -> Path | None:
    value = _expand(data.get(key), _load_folders(path, data), f"{key} in {path}")
    if value is None:
        return None
    if not isinstance(value, str) or not Path(value).expanduser().is_absolute():
        raise ToolError(f"{key} in {path} must be an absolute path.")
    return Path(value).expanduser()


PATCH_FOLDER = "patch"  # in target_projects, next to the projects: the patches of all of them


@dataclass(frozen=True)
class Projects:
    """The projects for the target boards. Without target_projects, as in older settings, there is only the default one."""

    folder: Path | None  # target_projects: one folder for each project
    default: Path | None  # project of [folders]: what a pipeline builds that names no directory

    @property
    def patches(self) -> Path | None:
        """Where the pages of the patches are: one place for all projects, or, in older settings, in the project."""
        return self.folder / PATCH_FOLDER if self.folder else self.default / "patches" if self.default else None

    @property
    def names(self) -> list[str]:
        if not self.folder:
            return [self.default.name] if self.default else []
        if not self.folder.is_dir():
            return []
        return sorted(path.name for path in self.folder.iterdir() if path.is_dir() and path.name != PATCH_FOLDER and not path.name.startswith("."))

    def find(self, name: str = "") -> Path:
        """Return the folder of a project; without a name, that of the default one."""
        if not name or self.default and name == self.default.name:
            if not self.default:
                raise ToolError("There is no project. Set project in [folders] of server.toml.")
            return self.default
        if name not in self.names:
            raise ToolError(f"There is no project {name}. Known: {', '.join(self.names) or 'none'}.")
        return self.folder / name

    def name_of(self, directory: Path) -> str:
        """Return the project that a directory is in, or "" if it is in none."""
        if not self.folder or not directory.is_relative_to(self.folder) or directory == self.folder:
            return ""
        name = directory.relative_to(self.folder).parts[0]
        return "" if name == PATCH_FOLDER else name


def load_projects() -> Projects:
    path, data = _read_config()
    folders = _load_folders(path, data)
    folder, default = (Path(folders[name]).expanduser() if name in folders else None for name in ("target_projects", "project"))
    if "target_projects" not in data.get("folders", {}):
        folder = None  # an older server with one project, which has its patches
    if folder and default and (default.parent != folder or default.name == PATCH_FOLDER):
        raise ToolError(f'project of [folders] in {path} must be a folder in target_projects, such as "{{target_projects}}/hello", and not {PATCH_FOLDER}.')
    return Projects(folder, default)


def load_pipelines_dir() -> Path | None:
    """Return the folder with one folder for each pipeline."""
    return _directory("pipelines_dir", *_read_config())


def select_worktree(config: PipelineConfig, worktree: str | None) -> PipelineConfig:
    """Return the pipeline for one Git worktree."""
    template = str(config.directory)
    if "{worktree}" not in template:
        if worktree:
            raise ToolError(f"Pipeline {config.name} does not use a worktree.")
        return config
    if not worktree or not DEVICE_NAME.fullmatch(worktree):
        raise ToolError(f"Pipeline {config.name} needs the directory name of a worktree, such as hello.")
    return replace(config, directory=Path(template.replace("{worktree}", worktree)))


def board_of_today(name: str, known: Iterable[str]) -> str:
    """Return the BOARD_ID for a name until v0.26.0, such as BD-Sim-1 with a "-" inside. A board that still has such a name keeps it."""
    return name if name in known else FORMER_BOARDS.get(name, name)


def select_board(config: PipelineConfig, board: str | None) -> PipelineConfig:
    """Return the pipeline for another board. Only boards in its settings are possible: firmware for another chip can damage one."""
    if board in FORMER_BOARDS:
        board = board_of_today(board, (config.board, *config.boards, *load_config().devices))
    if not board or board == config.board:
        return config
    if board not in config.boards:
        raise ToolError(f"{config.name} is not meant for {board!r}. Its boards: {', '.join([config.board, *config.boards])}. Add it to boards in its settings.")
    variables = {**config.variables, "DEVICE": board} if config.script else config.variables
    if board == NO_BOARD:
        return replace(config, device=None, board_id=board, variables=variables | {"DEVICE": ""} if config.script else variables)
    return replace(config, device=board, variables=variables)


def load_tools_dir() -> Path:
    """Return the folder for programs, mcp/tools."""
    folders = _load_folders(*_read_config())
    if "mcp" not in folders:
        raise ToolError(f"mcp is missing in [folders] of the configuration {config_path()}.")
    return Path(folders["mcp"]).expanduser() / "tools"


def target_tools_dir() -> Path | None:
    folders = _load_folders(*_read_config())
    return Path(folders["target_tools"]).expanduser() if "target_tools" in folders else None


def target_projects_dir() -> Path | None:
    """Return the folder with the projects as it is written, also if another setting is wrong."""
    folders = _load_folders(*_read_config())
    return Path(folders["target_projects"]).expanduser() if "target_projects" in folders else None


def target_dockers_dir() -> Path | None:
    """Return the folder with the Dockerfiles: target_dockers of [folders], or else the one beside target_projects."""
    folders = _load_folders(*_read_config())
    return Path(folders["target_dockers"]).expanduser() if "target_dockers" in folders else None


def cross_compilers() -> dict[str, dict[str, Path]]:
    """Return the cross compilers of each project: target_tools/<project>.toml has a name and the folder with the programs, there or anywhere else."""
    folder = target_tools_dir()
    return {file.stem: _read_compilers(file) for file in sorted(folder.glob("*.toml"))} if folder else {}


def _read_compilers(file: Path) -> dict[str, Path]:
    entry = _read_file(file)
    if not all(isinstance(value, str) and value for value in entry.values()):
        raise ToolError(f'{file} must only have lines such as gcc-arm = "/opt/gcc-arm-14.2/bin".')
    return {name: file.parent / Path(value).expanduser() for name, value in entry.items()}


def _usable(folders: Iterable[Path]) -> list[Path]:
    """Return those that exist and are not searched anyway, such as /usr/bin."""
    known = os.environ.get("PATH", os.defpath).split(os.pathsep)
    return [folder for folder in dict.fromkeys(folders) if folder.is_dir() and str(folder) not in known]


def _project_name(directory: Path, folders: dict[str, str]) -> str:
    """Return the project in target_projects that a directory is in, or ""."""
    projects = Path(folders.get("target_projects", "/")).expanduser()
    return directory.relative_to(projects).parts[0] if "target_projects" in folders and directory != projects and directory.is_relative_to(projects) else ""


def _project_tools(directory: Path, folders: dict[str, str]) -> list[Path]:
    """Return the cross compilers of the project that a directory is in. A folder that is missing is shown by config --check."""
    if "target_tools" not in folders or not (name := _project_name(directory, folders)):
        return []
    file = Path(folders["target_tools"]).expanduser() / f"{name}.toml"
    return _usable(_read_compilers(file).values()) if file.is_file() else []


def _project_docker(directory: Path, folders: dict[str, str]) -> Path | None:
    """Return the Dockerfile that names this project. Without Docker on this server, the project is built with its cross compilers."""
    if not (name := _project_name(directory, folders)) or not shutil.which("docker"):
        return None
    folder = Path(folders["target_dockers"]).expanduser()
    found = [file for file in dockerfiles(folder) if name in projects_of_dockerfile(file)]
    if len(found) > 1:
        raise ToolError(f"The project {name} is in {' and '.join(file.name for file in found)}. Leave it in one of them.")
    return found[0] if found else None


DOCKERFILE = re.compile(r"Dockerfile\.(?:host|target)\.[\w-]+\.(\d+(?:\.\d+)*)")  # with the version of the image


def dockerfiles(folder: Path) -> list[Path]:
    """Return the files Dockerfile.<host or target>.<name>.<version>, such as Dockerfile.target.arm.1.0 or Dockerfile.host.tools.1.0, without copies of an editor."""
    return sorted(file for file in folder.glob("Dockerfile.*") if DOCKERFILE.fullmatch(file.name))


def projects_of_dockerfile(dockerfile: Path) -> list[str]:
    """Return the projects of the line "# projects:". An older version that is only kept has none."""
    try:
        line = re.search(r"^# *projects:(.*)$", dockerfile.read_text(encoding="utf-8"), re.MULTILINE)
    except (OSError, UnicodeError) as exc:
        raise ToolError(f"{dockerfile} cannot be read: {exc}") from None
    return line[1].replace(",", " ").split() if line else []


def own_tools_path() -> list[Path]:
    """Return the folders with programs that are not of the system: the cross compilers of all projects, then mcp/tools. None without settings."""
    try:
        return [*_usable(path for paths in cross_compilers().values() for path in paths.values()), load_tools_dir()]
    except ToolError:
        return []


def own_tool(name: str) -> str | None:
    """Return a program in one of these folders."""
    return next((str(folder / name) for folder in own_tools_path() if (folder / name).is_file()), None)


def load_github_toolsets() -> list[str]:
    """Return what agents may use of the GitHub MCP: issues, and pull requests only if [github] says so."""
    path, data = _read_config(server=True)
    entry = data.get("github", {})
    toolsets = entry.get("toolsets", ["issues"]) if isinstance(entry, dict) else None
    if not isinstance(toolsets, list) or not toolsets or entry.keys() - {"toolsets"}:
        raise ToolError(f'[github] in {path} must look like toolsets = ["issues"].')
    if wrong := [str(name) for name in toolsets if name not in GITHUB_TOOLSETS]:
        raise ToolError(f"toolsets of [github] in {path} can have {', '.join(GITHUB_TOOLSETS)}, not {', '.join(wrong)}.")
    return toolsets


@dataclass
class PatchesConfig:
    """What happens with a PATCH_ID in the project of the target board."""

    approval_issue: str = "ask"  # patches of a GitHub issue. "ask": the owner approves each one there, with a label; "auto": an agent applies its own patches
    approval_local: str = "ask"  # all other patches. "ask": the user approves each one in a terminal
    apply: str = "source"  # or "yocto": add the patch as a file to a recipe
    branch: bool = True  # a new branch for each patch
    commit: bool = True  # the step after the approval
    push: bool = False


def load_patches_config() -> PatchesConfig:
    path, data = _read_config(server=True)
    entry = data.get("patches", {})
    known = {"approval": ("ask", "auto"), "approval_issue": ("ask", "auto"), "approval_local": ("ask", "auto"), "apply": ("source", "yocto"), "branch": (True, False), "commit": (True, False), "push": (True, False)}
    if not isinstance(entry, dict):
        raise ToolError(f"[patches] in {path} must be a table.")
    if unknown := entry.keys() - known.keys():
        raise ToolError(f"Unknown [patches] setting in {path}: {', '.join(sorted(unknown))}.")
    for name, value in entry.items():
        if not any(value is choice or isinstance(value, str) and value == choice for choice in known[name]):
            choices = " or ".join(f'"{choice}"' if isinstance(choice, str) else str(choice).lower() for choice in known[name])
            raise ToolError(f"{name} of [patches] in {path} must be {choices}.")
    both = {name: entry["approval"] for name in ("approval_issue", "approval_local") if "approval" in entry}  # until v0.28, one setting for both
    config = PatchesConfig(**both | {name: value for name, value in entry.items() if name != "approval"})
    if config.push and not config.commit:
        raise ToolError(f"push of [patches] in {path} also needs commit = true.")
    return config


@dataclass
class MonitorConfig:
    """How often the server is checked, and when a run counts as stalled. All in seconds."""

    check_seconds: int = 10  # between two checks of cables, tools, and runs
    llm_seconds: int = 60  # between two checks of the local LLM
    output_seconds: int = 10  # how often a step reports when it has last printed something
    stalled_seconds: int = 1800  # in one step, for a run whose usual time is not known
    shortest_stalled_seconds: int = 60  # a run is never called stalled before


MONITOR_LIMITS = {"check_seconds": (1, 60), "llm_seconds": (10, 3600), "output_seconds": (1, 600), "stalled_seconds": (60, 86400), "shortest_stalled_seconds": (10, 86400)}


def load_monitor_config() -> MonitorConfig:
    path, data = _read_config(server=True)
    entry = data.get("monitor", {})
    if not isinstance(entry, dict):
        raise ToolError(f"[monitor] in {path} must be a table.")
    if unknown := entry.keys() - MONITOR_LIMITS.keys():
        raise ToolError(f"Unknown [monitor] setting in {path}: {', '.join(sorted(unknown))}.")
    for name, value in entry.items():
        least, most = MONITOR_LIMITS[name]
        if type(value) is not int or not least <= value <= most:
            raise ToolError(f"{name} of [monitor] in {path} must be a whole number from {least} to {most}.")
    return MonitorConfig(**entry)


def has_db_branch() -> bool:
    return "db_branch" in _read_config(server=True)[1]


def load_db_branch_config() -> DbBranchConfig:
    path, data = _read_config(server=True)
    entry = data.get("db_branch")
    if not isinstance(entry, dict):
        raise ToolError(f"No [db_branch] table in {path}. See mcp/configs/server.toml.")
    if unknown := entry.keys() - {"repository", "server", "site", "publish_details", "former_names", "settings_versions"}:
        raise ToolError(f"Unknown [db_branch] setting in {path}: {', '.join(sorted(unknown))}.")
    config = DbBranchConfig(
        entry.get("repository", ""), entry.get("server", ""), entry.get("site", ""), entry.get("publish_details", False), entry.get("former_names", []),
        entry.get("settings_versions", 3),
    )
    if not isinstance(config.repository, str) or not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[\w.-]+", config.repository):
        raise ToolError(f"repository of [db_branch] in {path} must look like owner/name.")
    if not isinstance(config.server, str) or not re.fullmatch(r"[A-Za-z0-9][\w-]*", config.server):
        raise ToolError(f"server of [db_branch] in {path} must be a name of letters, digits, _ and -.")
    names = config.former_names
    if not isinstance(names, list) or not all(isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9][\w-]*", name) for name in names):
        raise ToolError(f'former_names of [db_branch] in {path} must be a list of names, such as ["server-a"].')
    if not isinstance(config.site, str) or not re.fullmatch(r"(https://[\w.-]+(/[\w.-]+)*/?)?", config.site):
        raise ToolError(f"site of [db_branch] in {path} must look like https://owner.github.io/name.")
    config.site = config.site.rstrip("/")
    if type(config.settings_versions) is not int or not 1 <= config.settings_versions <= MOST_SETTINGS_VERSIONS:
        raise ToolError(f"settings_versions of [db_branch] in {path} must be a number from 1 to {MOST_SETTINGS_VERSIONS}.")
    if type(config.publish_details) is not bool:
        raise ToolError(f"publish_details of [db_branch] in {path} must be true or false.")
    return config


def load_issues_config() -> IssuesConfig:
    path, data = _read_config(server=True)
    entry = data.get("issues")
    if not isinstance(entry, dict):
        raise ToolError(f"No [issues] table in {path}. See mcp/configs/server.toml.")
    defaults = {"repository": "", "pipelines": [], "repeat": 10, "most_repeats": 100, "worktree": "", "publish_details": False, "hil": False}
    if unknown := entry.keys() - defaults.keys():
        raise ToolError(f"Unknown [issues] setting in {path}: {', '.join(sorted(unknown))}.")
    for name, default in defaults.items():
        if type(entry.get(name, default)) is not type(default):
            raise ToolError(f"{name} of [issues] in {path} must be of type {type(default).__name__}.")
    config = IssuesConfig(**{**defaults, **entry})
    if not re.fullmatch(r"[A-Za-z0-9][\w.-]*/[\w.-]+", config.repository):
        raise ToolError(f"repository of [issues] in {path} must look like owner/name.")
    if not 1 <= config.repeat <= 1000 or not 1 <= config.most_repeats <= 1000:
        raise ToolError(f"repeat and most_repeats of [issues] in {path} must be from 1 to 1000.")
    return config


def known_tests() -> dict[str, dict]:
    """Return the tests of mcp/pytest by their CT_ID or DV_ID."""
    from sub_mcp.boards.known_tests import read_tests

    return {test["test_id"]: test for test in read_tests(tests_folder())}


def _matching(wanted: list[str]) -> list[dict]:
    """Return the CT_IDs of these names and groups that have a hil mode."""
    tests = known_tests()
    if unknown := [name for name in wanted if "*" not in name and tests and name not in tests]:
        raise ToolError(f"There is no test {unknown[0]}.")
    return [test for test in tests.values() if test["test_id"].startswith("CT-") and test["hil"] and any(fnmatchcase(test["test_id"], name) for name in wanted)]


def boards_of_test(test_id: str) -> list[str]:
    """Return the boards that a CT_ID can run on with hil, and NoBoard if it needs none."""
    config, needs = load_config(), _test_job().needs
    return [board for test in _matching([test_id]) for board in boards_for(test, needs, config.devices, config.no_board)]


def why_not(test_id: str, board: str, reserved: list[str] | None = None) -> str:
    """Return why this CT_ID cannot run on this board with hil, or "". reserved are the instruments of a run besides those of its board."""
    config = load_config()
    if board != NO_BOARD and board not in config.devices:
        return f"{board} is not in {BOARDS}"
    test = known_tests().get(test_id, {"test_id": test_id})
    problem, uses = check_test(test, board, _test_job().needs, config.devices, config.no_board)
    if problem or reserved is None:
        return problem
    entry = config.devices.get(board)
    own = [*entry.equipments, *([entry.power.supply] if entry.power else [])] if entry else []  # reserved together with the board
    if missing := [name for name in uses if name not in (*reserved, *own)]:
        return f"this run has not reserved {', '.join(missing)}. Add it to uses of the pipeline"
    return ""


def _with_board(config: PipelineConfig, wanted: list[str], mode: str | None, board: str) -> PipelineConfig:
    """Give a test its board. Every CT has one: a name of target_boards.toml, or NoBoard. No board is ever guessed."""
    settings = load_config()
    boards = [name for name, entry in settings.devices.items() if not entry.file]
    board = board_of_today(board, boards)
    if board != NO_BOARD and board not in boards:
        raise ToolError(f"There is no board {board!r}. Known: {', '.join([*boards, NO_BOARD])}.")
    if mode != "hil":  # simulated: the board is only named, and its limits are used
        return replace(config, board_id=board, variables=config.variables | {"DEVICE": "" if board == NO_BOARD else board, "BOARD_ID": board})
    if not (tests := _matching(wanted)):
        raise ToolError(f"{', '.join(wanted)} has no hil mode yet.")
    found = {test["test_id"]: check_test(test, board, config.needs, settings.devices, settings.no_board) for test in tests}
    if all(problem for problem, _ in found.values()):
        possible = list(dict.fromkeys(name for test in tests for name in boards_for(test, config.needs, settings.devices, settings.no_board)))
        why = "; ".join(list(dict.fromkeys(problem for problem, _ in found.values()))[:3])
        raise ToolError(f"{', '.join(wanted)} cannot run on {board}: {why}. " + (f"Choose the board {' or '.join(possible)}." if possible else "No board of this server fits."))
    uses = list(dict.fromkeys(name for problem, names in found.values() if not problem for name in names))
    entry = settings.no_board if board == NO_BOARD else settings.devices[board]
    device = None if board == NO_BOARD else board
    instruments = uses or list(entry.equipments)  # if there are several of a kind, the tests take the one that is locked
    chosen = {"DEVICE": device or "", "BOARD_ID": board, "EQUIPMENTS": ",".join(instruments)}
    return replace(config, device=device, board_id=board, uses=uses, variables=config.variables | chosen)


def select_test(config: PipelineConfig, test_id: str | None, mode: str | None, board: str | None = None) -> PipelineConfig:
    """Give the script $TEST_ID and $FIXTURE_MODE, which it passes on to pytest. board is the BOARD_ID of a test alone; without it, NoBoard."""
    if not test_id and not mode:
        return config
    wanted = config.test_groups.get(test_id, [test_id]) if test_id else []
    if wrong := [name for name in wanted if not TEST_ID.fullmatch(name)]:
        groups = f" or a group of {config.name}: {', '.join(config.test_groups)}" if config.test_groups else ""
        raise ToolError(f"{wrong[0]!r} is not a CT_ID or DV_ID such as CT-UART-001 or DV-ERC-*{groups}.")
    test_id = ",".join(wanted)
    chosen = {name: value for name, value in (("TEST_ID", test_id), ("FIXTURE_MODE", mode)) if value}
    reads = {"FIXTURE_MODE": "--test "}  # step --test takes the mode by itself
    if missing := [f"${name}" for name in chosen if name not in config.script and reads.get(name, name) not in config.script]:
        raise ToolError(f"The script of {config.name} does not use {' and '.join(missing)}, so it always runs the same tests.")
    uses = config.uses
    if mode == "hil" and config.uses_hil:
        names = [names for name in wanted for key, names in config.uses_hil.items() if fnmatchcase(name, key)]
        if not wanted or not all(any(fnmatchcase(name, key) for key in config.uses_hil) for name in wanted):
            raise ToolError(f"{config.name} needs one of these CT_IDs for hil: {', '.join(config.uses_hil)}.")
        uses = list(dict.fromkeys(uses + sum(names, [])))
        chosen["EQUIPMENTS"] = ",".join(uses)  # if there are several of a kind, the tests take the one that is locked
    if config.kind == "test":
        if not all(name.startswith("DV-") for name in wanted):
            return _with_board(replace(config, variables=config.variables | chosen), wanted, mode, board or NO_BOARD)
        if board not in (None, NO_BOARD):
            raise ToolError("A DV_ID checks the files of a design, so it has no board. Leave board out.")
        if mode == "hil":
            raise ToolError("A DV_ID reads only files, so it has no hil. For the real board, choose a CT_ID.")
    return replace(config, uses=uses, variables={**config.variables, **chosen})


# A test job. In hil mode, the tests first run once in mock, so a test that is broken itself never reaches the hardware.
TEST_JOB = "board-test"
TEST_SCRIPT = """
pytest="$(dirname "$LDM_PYTHON")/lnxdev-pytest"
[ -x "$pytest" ] || pytest="$(dirname "$LDM_PYTHON")/pytest"  # when the server itself is developed
if [ "$FIXTURE_MODE" = hil ]; then
    step mock env -u RUN_PREFIX "$pytest" -q "$MCP_DIR/pytest/test_cases" --test-id "$TEST_ID" --fixture-mode mock
fi
step tests "$pytest" -q "$MCP_DIR/pytest/test_cases" --test-id "$TEST_ID" --fixture-mode "$FIXTURE_MODE"
"""


def tests_folder() -> Path:
    folders = _load_folders(*_read_config())
    if "mcp" not in folders:
        raise ToolError(f"mcp is missing in [folders] of the configuration {config_path()}.")
    return Path(folders["mcp"]).expanduser() / "pytest"


def _test_job() -> PipelineConfig:
    folder, folders = tests_folder(), _load_folders(*_read_config())
    file = folder / "tests.toml"
    entry = _read_file(file) if file.exists() else {}
    if "uses_hil" in entry:
        raise ToolError(f"[uses_hil] in {file} is replaced since 0.26.0: a test needs channels, and not an instrument. Take [needs_channels], [needs_equipments], and [needs_second_board] from the new tests.toml.")
    if unknown := entry.keys() - {"timeout_seconds", "sec_run_interval", "test_groups", *NEEDS}:
        raise ToolError(f"Unknown setting in {file}: {', '.join(sorted(unknown))}.")
    needs = {table: entry.pop(table, {}) for table in NEEDS}
    for table, lines in needs.items():
        if not isinstance(lines, dict) or not all(TEST_ID.fullmatch(key) and isinstance(names, list) and names and all(isinstance(name, str) for name in names) for key, names in lines.items()):
            raise ToolError(f'{table} in {file} must look like "CT-UART-*" = ["IF-TA-UART"].')
    if wrong := [name for names in needs["needs_second_board"].values() for name in names if not name.startswith("IF-EQ-")]:
        raise ToolError(f"needs_second_board in {file} has {wrong[0]}. It must be a channel of an instrument, IF-EQ-, because only that is reserved.")
    tools = [path for name in ("mcp", "programs") if name in folders
             and (path := Path(folders[name]).expanduser() / ("tools" if name == "mcp" else "")).is_dir()]  # fmt: skip
    entry = entry | {"directory": str(folder), "tools": [str(tool) for tool in tools]}
    return replace(_parse_pipeline(str(file), TEST_JOB, entry, folders, TEST_SCRIPT), kind="test", needs=needs)


def load_tests(test_id: str = "CT-*", mode: str = "mock", board: str | None = None) -> PipelineConfig:
    """Return the job for a test, a group such as CT-UART-*, a group of tests.toml, or all checks of an HW_ID."""
    if HW_ID.fullmatch(test_id) and board not in (None, NO_BOARD):
        raise ToolError("The checks of an HW_ID read only files, so they have no board. Leave board out.")
    return load_design(test_id, mode) if HW_ID.fullmatch(test_id) else select_test(_test_job(), test_id, mode, board)


def load_design(name: str, mode: str = "mock") -> PipelineConfig:
    """Return the job with all DV_IDs of a design. They only read its files in the repository, so they need no board and no entry in the settings."""
    from pipeline_runner.result_folders import hw_of_tests  # it needs the settings

    designs = load_hw_ids()
    if name not in designs or not (tests := designs[name].get("tests")):
        raise ToolError("This server has no HW_ID with this name and with tests, see hw_ids.toml.")
    if mode != "mock":
        raise ToolError("The checks of an HW_ID read only files, so they have no hil. For the real board, choose a CT_ID.")
    if (newer := hw_of_tests({*tests})) != name:
        raise ToolError(f"The files now belong to {newer}, which has the same tests. Ask for {newer}.")
    return load_chosen_tests(tests)


def load_chosen_tests(test_ids: list[str], mode: str = "mock", board: str | None = None) -> PipelineConfig:
    """Return the job for several tests, such as all checks of an HW_ID, or the tests that have found a bug."""
    return select_test(replace(_test_job(), test_groups={"chosen": test_ids}), "chosen", mode, board)


def load_test_groups() -> dict[str, list[str]]:
    return _test_job().test_groups


def _board_of_cd(cd: CdId, devices: dict[str, DeviceEntry]) -> str:
    """Return the board of a CD_ID: the one that has it in cd_ids. Until 0.25.2 the CD_ID named its board itself."""
    found = [name for name, entry in devices.items() if cd.cd_id in entry.cd_ids]
    if len(found) > 1:
        raise ToolError(f"{cd.cd_id} is in cd_ids of {' and '.join(found)} in {BOARDS}. It belongs to one board: give each board a CD_ID of its own.")
    if found and cd.board and cd.board != found[0]:
        raise ToolError(f"{cd.cd_id} is in cd_ids of {found[0]} in {BOARDS}, but {IDS} has {cd.board}. Remove board there.")
    if not found and not cd.board:
        raise ToolError(f'{cd.cd_id} has no board. Add cd_ids = ["{cd.cd_id}"] to its board in {BOARDS}.')
    return found[0] if found else cd.board


def load_ids() -> tuple[dict[str, CiId], dict[str, CdId], dict[str, str]]:
    """Return every CI_ID and CD_ID, and why some cannot be used."""
    path, data = _read_config()
    folder, folders = _directory("pipelines_dir", path, data), _load_folders(path, data)
    if folder is None or not (folder / IDS).exists():
        return {}, {}, {}
    try:
        entries = _read_file(folder / IDS)
        common = _read_file(folder / COMMON) if (folder / COMMON).exists() else {}
    except ToolError as exc:
        return {}, {}, {IDS: str(exc)}
    ci_ids: dict[str, CiId] = {}
    cd_ids: dict[str, CdId] = {}
    bad: dict[str, str] = {}
    for name, entry in entries.items():
        where = f"[{name}] in {folder / IDS}"
        try:
            if CI_ID.fullmatch(name):
                ci_ids[name] = _parse_ci(where, name, entry, common, folders)
            elif CD_ID.fullmatch(name):
                cd_ids[name] = _parse_cd(where, name, entry, folders)
            else:
                raise ToolError(f"{where} must have a name such as CI-ESP32-001 or CD-ESP32-001.")
        except ToolError as exc:
            bad[name] = str(exc)
    for name in [name for name, cd in cd_ids.items() if cd.ci_id not in ci_ids]:
        bad[name] = f"[{name}] in {folder / IDS} needs a build, which is a CI_ID of this file."
        del cd_ids[name]
    devices = load_config().devices
    for name, cd in list(cd_ids.items()):
        try:
            cd_ids[name] = replace(cd, board=_board_of_cd(cd, devices))
        except ToolError as exc:
            bad[name] = str(exc)
            del cd_ids[name]
    for board, entry in devices.items():
        for name in {*entry.ci_ids, *entry.cd_ids} - ci_ids.keys() - cd_ids.keys() - bad.keys():
            bad[name] = f"{name} of {board} in {BOARDS} is not in {folder / IDS}."
    return ci_ids, cd_ids, bad


def sources_of_board(board: str) -> list[Path]:
    """The folders of the sources that are built for a board: those of its CD_IDs first, then those of its ci_ids."""
    entry = load_config().devices.get(board)
    if entry is None:
        return []
    ci_ids, cd_ids, _ = load_ids()
    names = [*(cd.ci_id for cd in cd_ids.values() if cd.board == board), *entry.ci_ids]
    return list(dict.fromkeys(ci_ids[name].directory for name in names if name in ci_ids))


def load_hw_ids() -> dict[str, dict]:
    """Return every HW_ID with its description, board, changes, based_on, and tests."""
    path, data = _read_config()
    folder = _directory("pipelines_dir", path, data)
    if folder is None or not (folder / HW_IDS).exists():
        return {}
    entries = _read_file(folder / HW_IDS)
    for name, entry in entries.items():
        where = f"[{name}] in {folder / HW_IDS}"
        if not HW_ID.fullmatch(name):
            raise ToolError(f"{where} must have a name such as HW-PCB-FILTER-001.")
        _id_table(where, entry, ("description", "board", "changes", "based_on"), ("tests",))
        if (board := entry.get("board")) and not re.fullmatch(r"BD-[A-Za-z0-9][\w.-]*", board):
            raise ToolError(f"board of {where} must be a BOARD_ID such as BD-AM62A7.")
        if (before := entry.get("based_on")) and before not in entries:
            raise ToolError(f"{where} is based on {before}, which is not in this file.")
    return entries


def _id_table(where: str, entry: object, texts: tuple[str, ...], lists: tuple[str, ...], tables: tuple[str, ...] = ()) -> dict:
    if not isinstance(entry, dict):
        raise ToolError(f"{where} must be a table.")
    if unknown := entry.keys() - {*texts, *lists, *tables}:
        raise ToolError(f"Unknown setting in {where}: {', '.join(sorted(unknown))}.")
    for key in texts:
        if not isinstance(entry.get(key, ""), str):
            raise ToolError(f"{key} of {where} must be text.")
    for key in lists:
        value = entry.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ToolError(f"{key} of {where} must be a list of texts.")
    for key in tables:
        if not isinstance(entry.get(key, {}), dict):
            raise ToolError(f"{key} of {where} must be a table.")
    return entry


def _parse_environment(where: str, entry: dict, folders: dict[str, str]) -> Environment:
    where = f"environment of {where}"
    entry = _id_table(where, entry, ("toolchain",), ("tools",), ("programs", "variables"))
    programs, variables = entry.get("programs", {}), entry.get("variables", {})
    if not all(re.fullmatch(r"[A-Za-z0-9_][\w.+-]*", name) and isinstance(version, str) for name, version in programs.items()):
        raise ToolError(f'programs in {where} must look like {{ "idf.py" = "v6.1.1", make = "" }}: names, and what the version must contain.')
    for name, value in variables.items():
        if not VARIABLE.fullmatch(name) or not isinstance(value, str) or name == "PATH":
            raise ToolError(f'variables in {where} must look like {{ IDF_TARGET = "esp32" }}. For PATH, use tools.')
        if SECRET.search(name):
            raise ToolError(f"{name} in {where} looks like a secret. The variables are kept with the build, so never write one here.")
    tools = [Path(_expand(tool, folders, f"tools in {where}")).expanduser() for tool in entry.get("tools", [])]
    if missing := [str(tool) for tool in tools if not (tool.is_absolute() and tool.is_dir())]:
        raise ToolError(f"tools in {where}: there is no folder {', '.join(missing)}.")
    return Environment(entry.get("toolchain", ""), programs, {name: _expand(value, folders, f"{name} in {where}") for name, value in variables.items()}, tools)


def _parse_flash(where: str, entry: dict) -> FlashSettings:
    where = f"flash of {where}"
    speed = entry.get("speed_khz", 0)
    entry = _id_table(where, {key: value for key, value in entry.items() if key != "speed_khz"}, ("method", "chip", "config"), ())
    settings = FlashSettings(entry.get("method", ""), entry.get("chip", ""), entry.get("config", ""), speed)
    if settings.method not in ("", *FLASH_METHODS):
        raise ToolError(f"method in {where} must be {', '.join(FLASH_METHODS)}.")
    if type(speed) is not int or not 0 <= speed <= 100_000:
        raise ToolError(f"speed_khz in {where} must be a whole number up to 100000.")
    if (speed or settings.config) and settings.method != "openocd":
        raise ToolError(f'config and speed_khz in {where} need method = "openocd".')
    return settings


def check_flash(cd: CdId) -> None:
    """Refuse a CD_ID whose settings do not fit its board, before anything is written."""
    board, wanted = load_config().devices.get(cd.board), cd.flash
    if board is None:
        raise ToolError(f"{cd.cd_id} is for {cd.board}, which is not in target_boards.toml.")
    method = "qemu" if board.target else "openocd" if board.openocd else "esptool" if board.esptool else "copy"
    if wanted.method and wanted.method != method:
        raise ToolError(f"{cd.cd_id} writes with {wanted.method}, but {cd.board} has {method} in target_boards.toml. Nothing was written.")
    if wanted.config and wanted.config != Path(board.openocd or "").name:
        raise ToolError(f"{cd.cd_id} needs the OpenOCD file {wanted.config}, but {cd.board} has {Path(board.openocd or '').name}. Nothing was written.")
    if wanted.chip and board.target and board.target != f"qemu-{wanted.chip}":
        raise ToolError(f"{cd.cd_id} is for the chip {wanted.chip}, but {cd.board} is {board.target}. Nothing was written.")
    if wanted.chip and board.esptool and board.esptool != wanted.chip:
        raise ToolError(f"{cd.cd_id} is for the chip {wanted.chip}, but {cd.board} is {board.esptool}. Nothing was written.")


def _id_steps(where: str, lines: list[str], folders: dict[str, str]) -> list[tuple[str, dict]]:
    """Read steps that are written as after the command "step"."""
    steps = []
    for line in lines:
        try:
            name, entry = parse(shlex.split(line))
        except ValueError as exc:
            raise ToolError(f"steps of {where}: {line!r}: {exc}.") from exc
        if "command" in entry:
            entry["command"] = _expand_command(entry["command"], folders)
        _parse_step(f"step {name} of {where}", name, entry)
        steps.append((name, entry))
    if len({name for name, _ in steps}) < len(steps):
        raise ToolError(f"steps of {where} need different names.")
    return steps


def _parse_ci(where: str, name: str, entry: object, common: dict, folders: dict[str, str]) -> CiId:
    entry = _id_table(where, entry, ("description", "directory", "firmware", "build_folder"), ("steps", "keep"), ("environment",))
    directory = Path(_expand(entry.get("directory") or common.get("directory", ""), folders, f"directory of {where}")).expanduser()
    if not directory.is_absolute() or "{worktree}" in str(directory):
        raise ToolError(f"{where} needs a directory with an absolute path.")
    steps, firmware, keep = _id_steps(where, entry.get("steps", []), folders), entry.get("firmware") or None, entry.get("keep", [])
    if not steps or not all(step.get("command") for _, step in steps):
        raise ToolError(f'{where} needs steps with commands, such as steps = ["build make"]. CI has no board.')
    if not firmware and not keep:
        raise ToolError(f"{where} needs firmware or keep: the files that CD gets.")
    for text in [*([firmware] if firmware else []), *keep]:
        if not Path(text).parts or Path(text).is_absolute() or ".." in Path(text).parts:
            raise ToolError(f"{text!r} of {where} must be a path inside the directory.")
    if build_folder := entry.get("build_folder", ""):
        if not re.fullmatch(r"[\w-][\w.-]*", build_folder) or any(Path(text).parts[0] != build_folder for text in [*([firmware] if firmware else []), *keep]):
            raise ToolError(f"build_folder of {where} must be the name of one folder in the directory, and firmware and keep must be in it.")
    if same := {"environment", "keep"} & {step for step, _ in steps}:
        raise ToolError(f"{where} cannot have a step {min(same)}: the runner has its own step with this name.")
    environment = _parse_environment(where, entry.get("environment", {}), folders)
    if not environment.tools:  # a CI_ID that names its own tools uses them
        environment.docker = _project_docker(directory, folders)
    if environment.docker:
        environment.installed = _project_tools(directory, folders)
    else:
        environment.tools += _project_tools(directory, folders)
    return CiId(name, entry.get("description", ""), directory, steps, firmware, keep, environment, build_folder)


def _parse_cd(where: str, name: str, entry: object, folders: dict[str, str]) -> CdId:
    entry = _id_table(where, entry, ("description", "build", "board"), ("steps",), ("flash",))
    if not CI_ID.fullmatch(entry.get("build", "")):
        raise ToolError(f'{where} needs a build, such as build = "CI-ESP32-001".')
    if "board" in entry and not DEVICE_NAME.fullmatch(entry["board"]):
        raise ToolError(f"board of {where} must be a name of {BOARDS}.")
    return CdId(name, entry.get("description", ""), entry["build"], entry.get("board", ""), _id_steps(where, entry.get("steps", []), folders), _parse_flash(where, entry.get("flash", {})))


def find_ci(name: str) -> CiId:
    ci_ids, _, bad = load_ids()
    if name not in ci_ids:
        raise ToolError(bad.get(name) or bad.get(IDS) or f"Unknown CI_ID {name!r}. Known: {', '.join(ci_ids) or 'none'}.")
    return ci_ids[name]


def find_cd(text: str) -> tuple[CdId, CiId, str | None]:
    """Read a CD_ID, or a CD_ID with a build such as CD-ESP32-001@6a48ae7. Without it, the newest build is meant."""
    name, at, build = text.partition("@")
    ci_ids, cd_ids, bad = load_ids()
    if name not in cd_ids:
        raise ToolError(bad.get(name) or bad.get(IDS) or f"Unknown CD_ID {name!r}. Known: {', '.join(cd_ids) or 'none'}.")
    if at and not BUILD.fullmatch(build):
        raise ToolError(f"{build!r} is not a build. Write the commit, for example {name}@6a48ae7.")
    return cd_ids[name], ci_ids[cd_ids[name].ci_id], build or None


def is_id(name: str) -> bool:
    return bool(CI_ID.fullmatch(name) or CD_ID.fullmatch(name.partition("@")[0]))


def load_id(name: str) -> PipelineConfig:
    """Return the job for a single CI_ID or CD_ID. It uses the runner, but is no pipeline."""
    path, data = _read_config()
    folders, file = _load_folders(path, data), load_pipelines_dir() / COMMON
    common = _read_file(file) if file.exists() else {}
    if CI_ID.fullmatch(name):
        ci = find_ci(name)
        return replace(_parse_pipeline(name, name, common | {"directory": str(ci.directory)}, folders, f"step build --ci {name}\n"), kind="CI")
    cd, ci, build = find_cd(name)
    check_flash(cd)
    from pipeline_runner.builds import Builds  # it needs this module

    if not (results := load_result_dir()):
        raise ToolError(f"{name} needs result_dir in the configuration, where CI keeps its builds.")
    Builds(results).find(ci.ci_id, build)  # refuse it before the board is reserved
    entry = common | {"directory": str(file.parent), "device": cd.board}  # it needs no source
    return replace(_parse_pipeline(name, cd.cd_id, entry, folders, f"step flash --cd {name}\n"), kind="CD")


def load_ci_cd(ci_id: str, cd_id: str) -> PipelineConfig:
    """Return the job that builds with a CI_ID, then brings this build onto the board of a CD_ID."""
    ci, (cd, needed, _) = find_ci(ci_id), find_cd(cd_id)
    if needed.ci_id != ci.ci_id:
        raise ToolError(f"{cd_id} uses the build of {needed.ci_id}, not of {ci_id}. Choose {needed.ci_id} with it.")
    check_flash(cd)
    path, data = _read_config()
    file = load_pipelines_dir() / COMMON
    entry = (_read_file(file) if file.exists() else {}) | {"directory": str(ci.directory), "device": cd.board}
    name, script = f"{ci_id}-{cd_id}", f"step build --ci {ci_id}\nstep flash --cd {cd_id}\n"
    return replace(_parse_pipeline(name, name, entry, _load_folders(path, data), script), kind="CD")


def name_of_today(name: str) -> str:
    """Return the PIPELINE_ID for a name until v0.26.0, or from before v0.17, which had no letters in front: "hello", or "Board-ESP32"."""
    name = name if name.startswith("PL-") else f"PL-{name.removeprefix('Board-')}"
    return PIPELINES.get(name, name)


def pipeline_of_today(name: str, known: Iterable[str]) -> str:
    """Return the PIPELINE_ID for an older name. A pipeline that still has this name, also a wrong one, is never exchanged for another."""
    return name if name in known else name_of_today(name)


CD_STEP = re.compile(r"\s--cd[ =]+[\"']?(CD-[A-Z0-9]+-\d{3})")


def _device_of_steps(name: str, used: list[str], cd_ids: dict[str, CdId], wrong: dict[str, str]) -> str:
    """Return the board of a pipeline without device: that of its CD_ID."""
    if missing := [one for one in used if one not in cd_ids]:
        raise ToolError(f"Pipeline {name} has no board: {wrong.get(missing[0]) or f'{missing[0]} is not in {IDS}.'}")
    boards = sorted({cd_ids[one].board for one in used})
    if len(boards) > 1:
        raise ToolError(f"Pipeline {name} has CD_IDs for {' and '.join(boards)}. A pipeline has one board.")
    return boards[0]


def load_pipelines() -> tuple[dict[str, PipelineConfig], dict[str, str]]:
    """Return the pipelines, and why files in pipelines_dir cannot be used. A bad file does not stop the others."""
    path, data = _read_config()
    folders = _load_folders(path, data)
    pipelines, ids = data.get("pipelines", {}), None
    if not isinstance(pipelines, dict):
        raise ToolError(f"Each pipeline in {path} must be a [pipelines.<name>] table.")
    good = {
        name: _parse_pipeline(f"[pipelines.{name}] in {path}", name, entry, folders) for name, entry in pipelines.items()
    }
    bad: dict[str, str] = {}
    if folder := _directory("pipelines_dir", path, data):
        common = _read_file(folder / COMMON) if (folder / COMMON).exists() else {}
        if unknown := common.keys() - COMMON_SETTINGS:
            raise ToolError(f"{folder / COMMON} cannot set {', '.join(sorted(unknown))} for all pipelines.")
        for file in sorted(set(folder.glob("*.toml")) - {folder / COMMON, folder / IDS, folder / HW_IDS}):
            bad[file.stem] = f"Move {file} into a folder of its own: {file.stem}/{file.name}, with {file.stem}.sh."
        for own in sorted(folder.iterdir()):
            name = own.name
            if not own.is_dir() or name.startswith((".", "_")):
                continue
            file, script = own / f"{name}.toml", own / f"{name}.sh"
            try:
                if missing := [path.name for path in (file, script) if not path.is_file()]:
                    raise ToolError(f"{own} needs {' and '.join(missing)}: the folder and its files have the same name.")
                if name in pipelines:
                    good.pop(name)
                    raise ToolError(f"Pipeline {name} is defined twice: in {path} and in {file}.")
                entry = tomllib.loads(file.read_text(encoding="utf-8"))
                tools = [entry.get("tools", []), common.get("tools", [])]
                if not all(isinstance(value, list) for value in tools):
                    raise ToolError(f"tools of {file} must be a list of folders.")
                steps = script.read_text(encoding="utf-8")
                if "device" not in entry and (used := CD_STEP.findall(re.sub(r"(?m)^\s*#.*$", "", steps))):
                    ids = ids or load_ids()
                    entry["device"] = _device_of_steps(name, used, *ids[1:])
                good[name] = _parse_pipeline(str(file), name, common | entry | {"tools": sum(tools, [])}, folders, steps)
            except (OSError, ValueError) as exc:
                bad[name] = f"Cannot read {own}: {exc}"
            except ToolError as exc:
                bad[name] = str(exc)
    return good, bad


def has_one_step(config: PipelineConfig) -> bool:
    if config.script:
        lines = "\n".join(line for line in config.script.splitlines() if not line.lstrip().startswith("#"))
        calls = re.findall(r"(?:^|[;&|{(!]|\b(?:do|then|else|if))[ \t]*step[ \t]", lines, re.MULTILINE)
        return len(calls) == 1 and not re.search(r"\b(?:for|while|until)\b|\(\)", lines)  # these can repeat the step
    return sum(map(len, (config.build, config.deploy, config.test, config.check))) + bool(config.firmware) == 1


def load_pipeline(name: str, one_step: bool = False) -> PipelineConfig:
    """Return a pipeline. It connects at least two steps; only the Build MCP also takes one with a single build step.

    A CI_ID or CD_ID is accepted as well: everything that runs a pipeline can run one of them alone.
    """
    if is_id(name) and load_pipelines_dir():
        return load_id(name)
    good, bad = load_pipelines()
    if name not in good and name not in bad and (today := name_of_today(name)) in good | bad:
        name = today
    if name in bad:
        raise ToolError(bad[name])
    if name not in good:
        raise ToolError(f"Unknown pipeline {name!r}. Known: {', '.join(good) or 'none'}.")
    if not one_step and has_one_step(good[name]):
        raise ToolError(
            f"{name} has only one step. A pipeline connects at least two, such as build and test. "
            "For one test, also repeated, use run_test or lnxdev-cli run; for one CI_ID or CD_ID, use it instead of the pipeline; for one build, its CI_ID with build_project."
        )
    return good[name]


def _parse_pipeline(
    where: str, name: str, entry: object, folders: dict[str, str], script: str | None = None
) -> PipelineConfig:
    if not DEVICE_NAME.fullmatch(name):
        raise ToolError(f"Invalid pipeline name in {where}.")
    if not isinstance(entry, dict):
        raise ToolError(f"{where} must be a table.")
    if entry.get("device") == NO_BOARD:  # the same as without device
        entry = {key: value for key, value in entry.items() if key != "device"}
    if script is not None and (steps := entry.keys() & set(STAGES)):
        raise ToolError(f"{where} has only settings. Write the steps of {', '.join(sorted(steps))} into {name}.sh.")
    own = STAGES if script is None else ("uses", "uses_hil", "test_groups", "timeout_seconds", "tools")
    if unknown := entry.keys() - {"directory", "device", "boards", "firmware", "report", "sec_run_interval", *own}:
        raise ToolError(f"Unknown setting in {where}: {', '.join(sorted(unknown))}.")
    for key in ("directory", "device", "firmware"):
        if not isinstance(entry.get(key, ""), str):
            raise ToolError(f"{key} of {where} must be text.")
    for key in ("report", "uses", "tools", "boards"):
        value = entry.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ToolError(f"{key} of {where} must be a list of texts.")
    if wrong := set(entry.get("report", [])) - set(REPORTS):
        raise ToolError(f"report of {where} can have only {', '.join(REPORTS)}, not {', '.join(sorted(wrong))}.")
    directory = Path(_expand(entry.get("directory", ""), folders, f"directory of {where}")).expanduser()
    if not directory.is_absolute():
        raise ToolError(f"{where} needs a directory with an absolute path.")
    device, firmware = entry.get("device") or None, entry.get("firmware") or None
    if firmware and not device:
        raise ToolError(f"{where} needs a device to flash the firmware onto.")
    boards = entry.get("boards", [])
    if boards and not device:
        raise ToolError(f"{where} needs a device, the board that is used without --board.")
    report, interval = entry.get("report", []), entry.get("sec_run_interval", 0)
    if type(interval) not in (int, float) or not 0 <= interval <= MOST_INTERVAL:
        raise ToolError(f"sec_run_interval of {where} must be a number of seconds from 0 to {MOST_INTERVAL}.")
    if script is not None:
        timeout = entry.get("timeout_seconds", 3600)
        if type(timeout) not in (int, float) or not 0 < timeout <= 7 * 86400:
            raise ToolError(f"timeout_seconds of {where} must be a positive number.")
        tools = _project_tools(directory, folders) + [Path(_expand(tool, folders, f"tools of {where}")).expanduser() for tool in entry.get("tools", [])]
        if missing := [str(tool) for tool in tools if not (tool.is_absolute() and tool.is_dir())]:
            raise ToolError(f"tools of {where}: there is no folder {', '.join(missing)}.")
        path = os.pathsep.join([*map(str, tools), os.environ.get("PATH", os.defpath)])
        variables = {
            f"{re.sub(r'[^A-Za-z0-9]', '_', key).upper()}_DIR": str(Path(value).expanduser())
            for key, value in folders.items()
        } | {"DEVICE": device or "", "FIRMWARE": firmware or "", "EQUIPMENTS": ",".join(entry.get("uses", [])), "PATH": path}
        uses_hil = entry.get("uses_hil", {})
        if not isinstance(uses_hil, dict) or not all(
            TEST_ID.fullmatch(key) and isinstance(names, list) and all(isinstance(item, str) for item in names)
            for key, names in uses_hil.items()
        ):
            raise ToolError(f'uses_hil of {where} must look like {{ "CT-FTDI-*" = ["ft2232"] }}.')
        groups = entry.get("test_groups", {})
        if not isinstance(groups, dict) or not all(
            TEST_GROUP.fullmatch(key) and isinstance(ids, list) and ids
            and all(isinstance(item, str) and TEST_ID.fullmatch(item) for item in ids)
            for key, ids in groups.items()
        ):  # fmt: skip
            raise ToolError(f'test_groups of {where} must look like {{ smoke = ["CT-UART-001", "CT-USB-*"] }}, with small letters.')
        return PipelineConfig(
            name, directory, device, firmware, [], [], [], [], report, script, entry.get("uses", []), timeout,
            uses_hil, groups, variables, boards, interval,
        )  # fmt: skip

    stages: dict[str, list[PipelineStep]] = {}
    for stage in STAGES:
        steps = entry.get(stage, {})
        if not isinstance(steps, dict):
            raise ToolError(f"{stage} of {where} must be a table of steps.")
        stages[stage] = [_parse_step(f"{stage}.{key} of {where}", key, step) for key, step in steps.items()]
        for step in stages[stage]:
            step.command = _expand_command(step.command, folders)
        for step in stages[stage]:
            _check_step(f"{stage}.{step.name} of {where}", stage, step, device, firmware)
    if same := {step.name for step in stages["test"]} & {step.name for step in stages["check"]}:
        raise ToolError(f"test and check of {where} both have a step {min(same)}. Their logs need different names.")
    if any(step.uses for stage in ("build", "deploy") for step in stages[stage]):
        raise ToolError(f"{where} can set uses only in test and check.")
    if firmware and any(step.name == "flash" for step in stages["deploy"]):
        raise ToolError(f"deploy.flash of {where} is the built-in step that flashes the firmware. Use another name.")
    if not any(stages.values()) and not firmware:
        raise ToolError(f"{where} has no steps.")
    return PipelineConfig(name, directory, device, firmware, **stages, report=report, boards=boards, sec_run_interval=interval)


def _check_step(where: str, stage: str, step: PipelineStep, device: str | None, firmware: str | None) -> None:
    if step.command:
        return
    if stage not in ("test", "check"):
        raise ToolError(f"{where} needs a command.")
    if (step.spi or step.i2c) and stage == "check":
        raise ToolError(f"{where} may only measure and read.")
    if step.instrument:
        return
    if not device:
        raise ToolError(f"{where} needs a device.")
    if step.gdb and not firmware:
        raise ToolError(f"{where} needs firmware for its symbols.")
    if stage == "check" and (step.send or step.power not in ("", "measure")):
        raise ToolError(f"{where} may only measure and read.")


def parse_script_step(config: PipelineConfig, stage: str, name: str, entry: dict) -> PipelineStep:
    """Check a step that the script of a pipeline asks for."""
    where = f"{stage}.{name} of {config.name}.sh"
    step = _parse_step(where, name, entry)
    _check_step(where, stage, step, config.device, config.firmware)
    if step.instrument and step.instrument not in config.uses:
        raise ToolError(f'{where} needs uses = ["{step.instrument}"] in {config.name}.toml, so that the run locks the instrument.')
    return step


def sec_pause_in_run(where: str, entry: dict) -> float:
    """Return how long the runner waits before a step, always in seconds, also if the setting has milliseconds."""
    if "msec_pause_in_run" in entry:
        if entry.keys() & {"sec_pause_in_run", OLD_PAUSE}:
            raise ToolError(f"{where} has sec_pause_in_run and msec_pause_in_run: use only one of them.")
        milliseconds = entry["msec_pause_in_run"]
        if type(milliseconds) not in (int, float) or not 0 <= milliseconds <= 86_400_000 or milliseconds != int(milliseconds):
            raise ToolError(f"msec_pause_in_run of {where} must be a whole number of milliseconds from 0.")
        return milliseconds / 1000
    seconds = entry.get("sec_pause_in_run", entry.get(OLD_PAUSE, 0))
    if type(seconds) not in (int, float) or not 0 <= seconds <= 86400:
        raise ToolError(f"sec_pause_in_run of {where} must be a number of seconds from 0.")
    return seconds


def _is_limit(limit: object) -> bool:
    if not isinstance(limit, dict) or not limit or limit.keys() - {"min", "max"}:
        return False
    return all(type(number) in (int, float) for number in limit.values())


def _parse_step(where: str, name: str, entry: object) -> PipelineStep:
    if not DEVICE_NAME.fullmatch(name):
        raise ToolError(f"Invalid name of {where}.")
    if not isinstance(entry, dict):
        raise ToolError(f'{where} must be a table such as {{ command = ["make"] }}.')
    if unknown := entry.keys() - {OLD_PAUSE, *PAUSES, *(field.name for field in fields(PipelineStep))} | entry.keys() & {"name"}:
        raise ToolError(f"Unknown setting in {where}: {', '.join(sorted(unknown))}.")
    for key in ("command", "gdb", "uart_command", "ssh_command", "uses", "channels"):
        value = entry.get(key, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ToolError(f'{key} of {where} must be a list of texts such as ["make", "all"].')
    for key in ("send", "expect", "power", "profiler", "measure", "spi", "i2c", "address"):
        if not isinstance(entry.get(key, ""), str):
            raise ToolError(f"{key} of {where} must be text.")
    for key in ("profile_seconds", "timeout_seconds", "off_seconds"):
        if type(entry.get(key, 1)) not in (int, float) or not 0 < entry.get(key, 1) <= 86400:
            raise ToolError(f"{key} of {where} must be a positive number.")
    sec_pause_in_run(where, entry)
    kinds = [key for key in ("command", "uart_command", "ssh_command", "power", "gdb", "profile_seconds", "measure", "spi", "i2c") if entry.get(key)]
    if len(kinds) > 1 or not (kinds or entry.get("expect")):
        raise ToolError(f"{where} needs one of command, uart_command, ssh_command, power, gdb, profile_seconds, measure, spi, i2c, or expect.")
    kind = kinds[0] if kinds else ""
    if kind in ("spi", "i2c"):
        _check_bus(where, kind, entry)
    elif bus := entry.keys() & {"address", "read", "hertz"}:
        raise ToolError(f"{min(bus)} of {where} needs spi or i2c.")
    elif entry.get("send") and kind or entry.get("expect") and kind in ("command", "profile_seconds", "measure"):
        raise ToolError(f"{where} cannot combine {kind} with send or expect.")
    if kind == "uart_command" and any(ord(char) < 32 or ord(char) == 127 for item in entry[kind] for char in item):
        raise ToolError(f"uart_command of {where} must not contain line breaks or control characters.")
    if kind == "uart_command" and len(shlex.join(entry[kind]).encode()) > 900:
        raise ToolError(f"uart_command of {where} is too long for a console.")
    if kind == "power":
        if entry["power"] not in POWER:
            raise ToolError(f"power of {where} must be one of {', '.join(POWER)}.")
        if entry.get("expect") and entry["power"] not in ("cycle", "on"):
            raise ToolError(f"{where} can combine expect only with power that is switched on.")
    if "off_seconds" in entry and entry.get("power") != "cycle":
        raise ToolError(f'off_seconds of {where} needs power = "cycle".')
    if entry.get("channels") and kind not in ("measure", "spi", "i2c"):
        raise ToolError(f"channels of {where} needs measure, spi, or i2c.")
    if entry.get("uses") and kind != "command":
        raise ToolError(f"uses of {where} needs a command.")
    profiler, own_program, script = entry.get("profiler", "").partition("=")
    if profiler and (kind != "command" or profiler not in PROFILERS):
        raise ToolError(f"profiler of {where} needs a command and must be one of {', '.join(PROFILERS)}.")
    if own_program and (profiler != "bpftrace" or not script.endswith(".bt") or script.startswith("-")):
        raise ToolError(f"profiler of {where}: only bpftrace takes an own program, as bpftrace=FILE.bt.")
    values = entry.get("values", {})
    if values and (kind not in ("command", "uart_command", "ssh_command", "power", "measure", "spi", "i2c") or entry.get("power") == "off"):
        raise ToolError(f"values of {where} needs a command, uart_command, ssh_command, measure, spi, i2c, or power that is measured.")
    if not isinstance(values, dict) or not all(_is_limit(limit) for limit in values.values()):
        raise ToolError(f"values of {where} must look like {{ MemAvailable = {{ min = 100000 }} }}, with min, max, or both.")
    return PipelineStep(
        name=name,
        command=entry.get("command", []),
        gdb=entry.get("gdb", []),
        profile_seconds=entry.get("profile_seconds", 0),
        send=entry.get("send", ""),
        expect=entry.get("expect", ""),
        timeout_seconds=entry.get("timeout_seconds", {"command": 600, "ssh_command": 60}.get(kind, 10)),
        uart_command=entry.get("uart_command", []),
        ssh_command=entry.get("ssh_command", []),
        power=entry.get("power", ""),
        off_seconds=entry.get("off_seconds", 2),
        values=values,
        uses=[entry[kind]] if kind in ("measure", "spi", "i2c") else entry.get("uses", []),
        measure=entry.get("measure", ""),
        channels=entry.get("channels", []),
        spi=entry.get("spi", ""),
        i2c=entry.get("i2c", ""),
        address=entry.get("address", ""),
        read=entry.get("read", 0),
        hertz=entry.get("hertz", 100_000),
        profiler=entry.get("profiler", ""),
        sec_pause_in_run=sec_pause_in_run(where, entry),
    )


def bus_bytes(text: str) -> bytes:
    """Return the bytes of a text such as "9f 00 00"."""
    if not re.fullmatch(r"([0-9A-Fa-f]{2}(\s+|$))+", text):
        raise ToolError(f"{text!r} must be bytes such as 9f 00 00.")
    return bytes.fromhex(text)


def _check_bus(where: str, kind: str, entry: dict) -> None:
    channels, count, read, hertz = entry.get("channels", []), {"spi": 4, "i2c": 2}[kind], entry.get("read", 0), entry.get("hertz", 1)
    names = "clock, MOSI, MISO, and select, such as D0,D1,D2,D3" if kind == "spi" else "SCL and SDA, such as D4,D5"
    if len(set(channels)) != count or len(channels) != count or not all(re.fullmatch(r"D(1[0-5]|\d)", channel) for channel in channels):
        raise ToolError(f"channels of {where} must be the pins {names}.")
    try:
        sent = bus_bytes(entry["send"]) if entry.get("send") else b""
        bus_bytes(entry.get("expect") or "00")
    except ToolError as exc:
        raise ToolError(f"{where}: {exc}") from None
    if type(read) is not int or not 0 <= read <= 256 or len(sent) > 256:
        raise ToolError(f"{where} can send and read up to 256 bytes.")
    if type(hertz) not in (int, float) or not 0 < hertz <= 10_000_000:
        raise ToolError(f"hertz of {where} must be up to 10000000.")
    if kind == "spi" and (not sent or read or entry.get("address")):
        raise ToolError(f"{where} needs send, and neither read nor address: SPI returns as many bytes as it sends. Send 00 for each byte to read.")
    if kind == "i2c" and not (sent or read):
        raise ToolError(f"{where} needs send, read, or both.")
    if kind == "i2c" and (not re.fullmatch(r"0x[0-9A-Fa-f]{2}", entry.get("address", "")) or not 0x08 <= int(entry["address"], 16) <= 0x77):
        raise ToolError(f"address of {where} must be the 7-bit address, from 0x08 to 0x77.")


def _parse_power(where: str, entry: dict, devices: dict) -> PowerConfig | None:
    power = entry.get("power")
    if power is None:
        return None
    if entry.get("target"):
        raise ToolError(f"{where}: a virtual board has no power supply.")
    if not isinstance(power, dict) or power.keys() - {"supply", "channel", "max_current"}:
        raise ToolError(f'{where} must look like {{ supply = "psu-1", channel = 1, max_current = 0.5 }}.')
    supply, channel, limit = power.get("supply"), power.get("channel"), power.get("max_current")
    if not isinstance(supply, str) or not devices.get(supply, {}).get("scpi"):
        raise ToolError(f"{where} needs a supply, which is the name of a device with scpi.")
    if channel is not None and (type(channel) is not int or not 1 <= channel <= 99):
        raise ToolError(f"channel of {where} must be a number from 1.")
    if type(limit) not in (int, float) or not 0 < limit < 1000:
        raise ToolError(f"{where} needs max_current in ampere. It protects the board from a short circuit.")
    return PowerConfig(supply, channel, limit)


def _openocd_file(name: str | None, path: Path, data: dict) -> str | None:
    """Return the path of an OpenOCD configuration. A name alone is in mcp/configs."""
    if name is None:
        return None
    folders = _load_folders(path, data)
    file = Path(_expand(name, folders, f"openocd in {path}")).expanduser()
    if file.is_absolute():
        return str(file)
    if "mcp" not in folders:
        raise ToolError(f"openocd in {path} needs an absolute path, because mcp is missing in [folders].")
    return str(Path(folders["mcp"]).expanduser() / "configs" / file)


def _is_levels(levels: object) -> bool:
    return isinstance(levels, list) and bool(levels) and all(type(level) is int and level in (0, 1) for level in levels)


def _check_bench(where: str, entry: dict, equipment: bool) -> None:
    """Check what the tests CT-BENCH-* use: limits of a board, a query of an instrument, and the settings of a Saleae."""
    limits = entry.get("limits", {})
    if not isinstance(limits, dict) or not all(
        isinstance(limit, dict) and isinstance(limit.get("channel", ""), str) and _is_limit({key: value for key, value in limit.items() if key != "channel"}) for limit in limits.values()
    ):
        raise ToolError(f"limits of {where} must look like {{ voltage = {{ min = 3.2, max = 3.4, channel = \"IF-EQ-SUPPLY-PSU-1\" }} }}, with min, max, or both.")
    if limits and equipment:
        raise ToolError(f"limits of {where} is only for boards.")
    drive = entry.get("drive", {})
    if not isinstance(drive, dict) or not all(re.fullmatch(r"DIO([0-9]|1[0-5])", pin) and _is_levels(levels) for pin, levels in drive.items()):
        raise ToolError(f"drive of {where} must look like {{ DIO0 = [0, 1] }}, with DIO0 to DIO15 and the levels 0 and 1.")
    if drive and equipment:
        raise ToolError(f"drive of {where} is only for boards.")
    if "query" in entry and (not isinstance(entry["query"], str) or not re.fullmatch(r"[ -~]*\?[ -~]*", entry["query"]) or "scpi" not in entry):
        raise ToolError(f'query of {where} needs scpi, and must be a question such as "MEAS:VOLT:DC?".')
    if "logic2" in entry and not GDB_ADDRESS.fullmatch(str(entry["logic2"])):
        raise ToolError(f"logic2 of {where} must look like 127.0.0.1:10430.")
    for key in ("sample_rate", "analog_sample_rate"):
        if type(entry.get(key, 1)) is not int or entry.get(key, 1) < 1:
            raise ToolError(f"{key} of {where} must be a whole number of samples in a second.")
    if type(entry.get("capture_seconds", 1)) not in (int, float) or not 0 < entry.get("capture_seconds", 1) <= 600:
        raise ToolError(f"capture_seconds of {where} must be from 0 to 600.")


def _equipment_of(where: str, text: str, equipment: dict[str, tuple[Path, dict]]) -> str:
    """Return the instrument for "test_equipments.ft2232.toml", or "test_equipments.ft2232.toml:ft2232" when the file has several. Its name alone is also possible."""
    file, _, wanted = text.partition(":")
    if not file.endswith(".toml"):
        return text
    found = [name for name, (path, _) in equipment.items() if path.name.removeprefix("pytest.") == file.removeprefix("pytest.")]
    if not found:
        raise ToolError(f"{where} has {file}, but this file is missing or has no instrument.")
    if wanted and wanted not in found or not wanted and len(found) > 1:
        raise ToolError(f'{where} must name one instrument of {file}, such as "{file}:{found[0]}". It has {", ".join(found)}.')
    return wanted or found[0]


def _check_channels(where: str, name: str, entry: dict) -> None:
    """Refuse channels that do not fit the connections of the board. Without the USB ID, because that can change."""
    right = names_of_board(name, entry)
    if not isinstance(entry["channels"], list) or sorted(map(str, entry["channels"])) != sorted(right):
        raise ToolError(f"{where} must be {json.dumps(right)}: openocd gives JTAG, serial or target gives UART, and ssh gives MAC.")


def _read_boards(path: Path, data: dict) -> tuple[dict[str, dict], dict | None]:
    """Return the boards with their limits, and [target.NoBoard]. Until 0.25.2 a board was [devices.<name>], with its limits inside."""
    for key in ("target", "devices", "limits"):
        if not isinstance(entries := data.get(key, {}), dict) or not all(isinstance(entry, dict) for entry in entries.values()):
            raise ToolError(f"Each table in {path} must be a [target.<BOARD_ID>] or [limits.<BOARD_ID>] table.")
    old, new, limits = (data.get(key, {}) for key in ("devices", "target", "limits"))
    if twice := old.keys() & new.keys():
        raise ToolError(f"{min(twice)} is twice in {path}: as [target.{min(twice)}], and as [devices.{min(twice)}] with the old name. Remove one.")
    boards = {name: dict(entry) for name, entry in (old | new).items()}
    for name, values in limits.items():
        if name not in boards or name == NO_BOARD:
            raise ToolError(f"[limits.{name}] in {path} has no board [target.{name}].")
        if "limits" in boards[name]:
            raise ToolError(f"{name} in {path} has limits twice. Leave only [limits.{name}].")
        boards[name]["limits"] = values
    no_board = boards.pop(NO_BOARD, None)
    if no_board and (unknown := {key for key, value in no_board.items() if key not in ("description", "equipments") and value}):
        raise ToolError(f"[target.{NO_BOARD}] in {path} has {', '.join(sorted(unknown))}, but it is no board. It can only have description and equipments.")
    return boards, no_board


def _limits_of(where: str, limits: dict[str, dict], names: list[str]) -> dict[str, dict[str, float]]:
    """Return the limits without their channel, which must be one of the board."""
    for name, limit in limits.items():
        if (channel := limit.get("channel")) is not None and bare(channel) not in names:
            raise ToolError(f"{name} in limits of {where} is measured by {channel}, which this board does not have. It has: {', '.join(names) or 'none'}.")
    return {name: {key: value for key, value in limit.items() if key != "channel"} for name, limit in limits.items()}


def load_config() -> DeviceConfig:
    path, data = _read_config()
    devices, no_board = _read_boards(path, data)
    main_path, equipment = path, _read_equipment(path)
    if twice := devices.keys() & equipment.keys():
        name = min(twice)
        raise ToolError(f"{name} is both in {path} and in {equipment[name][0]}.")
    devices = devices | {name: entry for name, (_, entry) in equipment.items()}
    for name, entry in devices.items():
        path = equipment[name][0] if name in equipment else main_path
        if name in equipment and (board := entry.keys() & {"target", "serial", "gdb", "openocd", "esptool", "power", "ssh", "console", "console_login"}):
            raise ToolError(f"{name} in {path} has {', '.join(sorted(board))}, which is for a board. Boards are in {main_path}.")
        # The name becomes a file name in lock_dir.
        if not DEVICE_NAME.fullmatch(name):
            raise ToolError(f"Invalid device name {name!r} in {path}.")
        if entry.get("target") not in (None, *TARGETS):
            raise ToolError(f"Unknown target for {name} in {path}. Supported: {', '.join(TARGETS)}.")
        if entry.get("target") and ("serial" in entry or "gdb" in entry):
            raise ToolError(f"{name} in {path} is a virtual board, which has its own serial and gdb connection.")
        if "openocd" in entry:
            if entry.keys() & {"target", "gdb"}:
                raise ToolError(f"{name} in {path} has openocd, which already gives it flash, reset, and GDB. Remove target and gdb.")
            if not isinstance(entry["openocd"], str) or not re.fullmatch(r"[\w./{}+ -]+\.cfg", entry["openocd"]):
                raise ToolError(f"openocd of {name} in {path} must be a file such as BD-A.cfg.")
        if "esptool" in entry:
            if entry["esptool"] not in ESPTOOL_CHIPS:
                raise ToolError(f"esptool of {name} in {path} must be the chip: {', '.join(ESPTOOL_CHIPS)}.")
            if "serial" not in entry or entry.keys() & {"target", "openocd"}:
                raise ToolError(f"{name} in {path} has esptool, which needs serial, and no target or openocd.")
        if not str(entry.get("serial", "/")).startswith("/"):
            raise ToolError(f"serial of {name} in {path} must be an absolute path such as /dev/ttyUSB0.")
        if type(entry.get("baudrate", 1)) is not int:
            raise ToolError(f"baudrate of {name} in {path} must be a number.")
        if "gdb" in entry and not GDB_ADDRESS.fullmatch(str(entry["gdb"])):
            raise ToolError(f"gdb of {name} in {path} must look like localhost:3333.")
        if "ssh" in entry and not SSH_HOST.fullmatch(str(entry["ssh"])):
            raise ToolError(f"ssh of {name} in {path} must look like root@board.example.")
        if "console" in entry and (entry["console"] != "linux" or "serial" not in entry):
            raise ToolError(f'console of {name} in {path} can only be "linux", for a board with a serial port and an open shell on it.')
        if "console_login" in entry:
            login = entry["console_login"]
            if "console" not in entry or not isinstance(login, dict) or not {"user"} <= login.keys() <= {"user", "password_file"}:
                raise ToolError(f'console_login of {name} in {path} must look like {{ user = "root", password_file = "~/.config/lnxdev-mcp/{name}.password" }}, and needs console = "linux".')
            if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", str(login["user"])):
                raise ToolError(f"user in console_login of {name} in {path} must be the name of an account.")
            if not Path(str(login.get("password_file", "/"))).expanduser().is_absolute():
                raise ToolError(f"password_file in console_login of {name} in {path} must be an absolute path.")
        if "usb_id" in entry and not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{4}", str(entry["usb_id"])):
            raise ToolError(f'usb_id of {name} in {path} must look like "0403:6010", in small letters as lsusb shows it.')
        if "serial_number" in entry and (not isinstance(entry["serial_number"], str) or "usb_id" not in entry):
            raise ToolError(f"serial_number of {name} in {path} must be text in quotes and needs a usb_id.")
        if "usb_port" in entry and (not re.fullmatch(r"\d+-\d+(\.\d+)*", str(entry["usb_port"])) or "usb_id" not in entry):
            raise ToolError(f'usb_port of {name} in {path} must look like "1-3", its place on the USB, and needs a usb_id.')
        if "mock" in entry and (name not in equipment or entry["mock"] is not True or entry.keys() - {"description", "mock", "board_changes"}):
            raise ToolError(f"mock of {name} in {path} is only for a simulated instrument, which has nothing else than description and board_changes.")
        if name in equipment:
            check_changes(f"{name} in {path}", entry)
        elif "board_changes" in entry:
            raise ToolError(f"board_changes of {name} in {path} is only for instruments.")
        if type(entry.get("allow_outputs", False)) is not bool:
            raise ToolError(f"allow_outputs of {name} in {path} must be true or false.")
        _check_bench(f"{name} in {path}", entry, name in equipment)
        if "hw_id" in entry:
            raise ToolError(f'hw_id of {name} in {path} is a list now: hw_ids = ["HW-APP-001"].')
        designs = entry.get("hw_ids", [])
        if name in equipment and designs or not isinstance(designs, list) or not all(isinstance(design, str) and HW_ID.fullmatch(design) for design in designs):
            raise ToolError(f'hw_ids of {name} in {path} is only for boards, and must be a list of names such as ["HW-APP-001", "HW-PCB-FILTER-001"].')
        if len({design.rpartition("-")[0] for design in designs}) < len(designs):
            raise ToolError(f"hw_ids of {name} in {path} has a design twice. A board has only one version of it.")
        for key, form, example in (("ci_ids", CI_ID, "CI-ESP32-001"), ("cd_ids", CD_ID, "CD-ESP32-001")):
            ids = entry.get(key, [])
            if name in equipment and key in entry or not isinstance(ids, list) or not all(isinstance(one, str) and form.fullmatch(one) for one in ids):
                raise ToolError(f'{key} of {name} in {path} is only for boards, and must be a list of names such as ["{example}"].')
        used = entry.get("equipments", [])
        if not isinstance(used, list) or not all(isinstance(other, str) for other in used):
            raise ToolError(f'equipments of {name} in {path} must be a list of names such as ["ft2232"].')
        if used and name in equipment:
            raise ToolError(f"equipments of {name} in {path} is only for boards.")
        if used:
            devices[name] = entry = entry | {"equipments": [_equipment_of(f"equipments of {name} in {path}", other, equipment) for other in used]}
            used = entry["equipments"]
        if unknown := [other for other in used if other not in equipment]:
            raise ToolError(f"equipments of {name} in {path} has {unknown[0]}, which is in no {EQUIPMENT_FILES}.")
        if name not in equipment and "channels" in entry:
            _check_channels(f"channels of {name} in {path}", name, entry)
        channels = entry.get("channels", {}) if name in equipment else {}
        if not isinstance(channels, dict) or not all(isinstance(value, list) for value in channels.values()):
            raise ToolError(f'channels of {name} in {path} must look like {{ A = ["jtag"], B = ["uart"] }}.')
        pins = entry.get("input_only_pins", {})
        if not isinstance(pins, dict) or not all(isinstance(reason, str) for reason in pins.values()):
            raise ToolError(f'input_only_pins of {name} in {path} must look like {{ ADBUS2 = "why" }}.')
        if "scpi" in entry:
            if entry.keys() & {"target", "serial", "gdb", "openocd", "power", "ssh"}:
                raise ToolError(f"{name} in {path} is an instrument with scpi, so it cannot also be a board.")
            if not re.fullmatch(r"/\S+|[A-Za-z0-9.-]+:[0-9]{1,5}", str(entry["scpi"])):
                raise ToolError(f"scpi of {name} in {path} must look like psu.example:5025 or /dev/ttyUSB1.")
        if "digilent" in entry:
            if entry.keys() & {"target", "serial", "gdb", "openocd", "power", "ssh", "scpi"}:
                raise ToolError(f"{name} in {path} is a Digilent device, so it cannot have another connection.")
            if not isinstance(entry["digilent"], str) or not re.fullmatch(r"[A-Za-z0-9]+", entry["digilent"]):
                raise ToolError(f'digilent of {name} in {path} must be "auto" or a serial number in quotes.')
    path = main_path
    instruments = {name: entry for name, entry in devices.items() if name in equipment}
    for name, entry in devices.items():
        if name not in equipment:
            supply = entry["power"].get("supply") if isinstance(entry.get("power"), dict) else None  # until 0.25.2, only power named it
            connected = [*entry.get("equipments", []), *([supply] if supply in instruments and supply not in entry.get("equipments", []) else [])]
            changed = with_equipments(f"equipments of {name} in {path}", name, entry | {"equipments": connected}, instruments)
            devices[name] = changed | {"equipments": entry.get("equipments", []), "limits": _limits_of(f"{name} in {path}", entry.get("limits", {}), changed["names"])}
        else:
            devices[name] = entry | {"names": names_of_equipment(name, entry)}
    if no_board is None:  # older settings: the instruments that belong to no board
        connected = {other for entry in devices.values() for other in entry.get("equipments", [])} | {entry["power"].get("supply") for entry in devices.values() if isinstance(entry.get("power"), dict)}
        free = [name for name, entry in instruments.items() if name not in connected and not entry.get("mock")]
    else:
        used = no_board.get("equipments", [])
        if not isinstance(used, list) or not all(isinstance(other, str) for other in used):
            raise ToolError(f'equipments of {NO_BOARD} in {path} must be a list such as ["test_equipments.digilent.toml"].')
        free = [_equipment_of(f"equipments of {NO_BOARD} in {path}", other, equipment) for other in used]
        if unknown := [name for name in free if name not in instruments or instruments[name].get("mock")]:
            raise ToolError(f"equipments of {NO_BOARD} in {path} has {unknown[0]}, which is no real instrument.")
        if both := [(name, other) for name, entry in devices.items() if name not in equipment
                    for other in [*entry.get("equipments", []), *([entry["power"].get("supply")] if isinstance(entry.get("power"), dict) else [])] if other in free]:
            raise ToolError(f"{both[0][1]} in {path} belongs to {both[0][0]}, and is also in equipments of {NO_BOARD}. Leave it only where it is connected: a test on {NO_BOARD} could drive the board.")
    power = {name: _parse_power(f"power of {name} in {path}", entry, devices) for name, entry in devices.items()}

    return DeviceConfig(
        lock_dir=_directory("lock_dir", path, data) or DEFAULT_LOCK_DIR.expanduser(),
        devices={
            name: DeviceEntry(
                description=str(entry.get("description", "")),
                target=entry.get("target"),
                serial=entry.get("serial"),
                baudrate=entry.get("baudrate", 115200),
                gdb=entry.get("gdb"),
                openocd=_openocd_file(entry.get("openocd"), main_path, data),
                esptool=entry.get("esptool"),
                scpi=entry.get("scpi"),
                ssh=entry.get("ssh"),
                console="linux" if entry.get("target") == LINUX else entry.get("console", ""),
                console_login=entry.get("console_login", {}),
                digilent=entry.get("digilent"),
                usb_id=entry.get("usb_id"),
                serial_number=entry.get("serial_number"),
                board=str(entry.get("board", "")),
                hw_ids=tuple(entry.get("hw_ids", ())),
                ci_ids=tuple(entry.get("ci_ids", ())),
                cd_ids=tuple(entry.get("cd_ids", ())),
                equipments=entry.get("equipments", []),
                query=entry.get("query", ""),
                logic2=entry.get("logic2"),
                sample_rate=entry.get("sample_rate", 10_000_000),
                analog_sample_rate=entry.get("analog_sample_rate", 625_000),
                capture_seconds=entry.get("capture_seconds", 1.0),
                limits=entry.get("limits", {}),
                drive=entry.get("drive", {}),
                allow_outputs=entry.get("allow_outputs", False),
                channels=entry.get("channels", {}) if name in equipment else {},
                input_only_pins=entry.get("input_only_pins", {}),
                power=power[name],
                names=tuple(entry["names"]),
                add_channels=tuple(entry.get("board_changes", {}).get("add_channels", ())),
                only_ct=tuple(entry.get("only_ct", ())),
                file=file_of(equipment[name][0].name, entry) if name in equipment else "",
                mock=entry.get("mock", False),
                usb_port=entry.get("usb_port"),
            )
            for name, entry in devices.items()
        },
        no_board=DeviceEntry(
            str((no_board or {}).get("description", "")), None, None, 115200, None, equipments=free,
            names=tuple(dict.fromkeys(one for name in free for one in names_of_equipment(name, instruments[name]))),
        ),
    )  # fmt: skip


OLD_FIELDS = {"job_id": "run_id", "failed_job": "failed_run", "verified_job": "verified_run"}


def new_names(data: dict) -> dict:
    """Return stored data with the names of today. Files from before the RUN_ID call it job_id."""
    return {OLD_FIELDS.get(key, key): value for key, value in data.items()}
