#!/usr/bin/env bash
# Runs on the Linux server, started by scripts/install_server.py. It creates ~/workspace, installs the server into
# ~/.local, and starts the Main MCP. Safe to run again: it then updates the server and keeps every existing file.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
workspace="$HOME/workspace"
service=true
commit=unknown version=unknown
while (($#)); do
    case "$1" in
        --no-service) service=false ;;
        --commit) commit="${2:?}"; shift ;;
        --version) version="${2:?}"; shift ;;
        -*) echo "Usage: $0 [--no-service] [--commit ID] [--version TAG] [workspace]" >&2; exit 2 ;;
        *) workspace="$1" ;;
    esac
    shift
done

fail() {
    echo "Error: $1" >&2
    exit 1
}

[[ "$(uname -s)" == Linux ]] || fail "run this script on the Linux development server."
[[ "$workspace" == /* ]] || fail "the workspace must be an absolute path."
[[ "$workspace" != *[[:space:]\"\\%]* ]] || fail "the path of the workspace must not contain spaces, quotes, \\, or %."
python3 -c 'import sys, ensurepip; sys.exit(sys.version_info < (3, 12))' 2>/dev/null \
    || fail "Python 3.12 or later with venv is required. On Ubuntu: sudo apt install python3 python3-venv"

echo "1. Folders in $workspace"
mkdir -p "$workspace"/mcp/{configs,pipeline_runner,tools,pytest,main_mcp,sub_mcp/{build,profiling,boards,equipment}} \
    "$workspace"/result  # each board gets its folder with its first job

echo "2. Installation"
installed="$HOME/.local/share/lnxdev-mcp"
bin="$HOME/.local/bin"
[[ -x "$installed/bin/python" ]] || python3 -m venv "$installed"
wheels="$(mktemp -d)"  # built once: the first command installs what it needs, the second one replaces the same version
"$installed/bin/python" -m pip wheel --quiet --disable-pip-version-check --no-deps --wheel-dir "$wheels" "$root"
wheel="$(echo "$wheels"/lnxdev_mcp-*.whl)"
"$installed/bin/python" -m pip install --quiet --disable-pip-version-check "$wheel[pytest]"
"$installed/bin/python" -m pip install --quiet --disable-pip-version-check --no-deps --force-reinstall "$wheel"
rm -r "$wheels"
mkdir -p "$bin"
for command in lnxdev-agent_mcp lnxdev-main_mcp lnxdev-cli lnxdev-config lnxdev-pipeline lnxdev-board-test lnxdev-mcp-pr lnxdev-mcp-issues lnxdev-github-mcp \
    lnxdev-thermal lnxdev-pcb-order lnxdev-patch lnxdev-report lnxdev-pytest; do
    ln -sfn "$installed/bin/$command" "$bin/$command"
done
# lnxdev-cli install runs these scripts later. They find their files as in the repository.
rm -rf "$installed/setup"
mkdir -p "$installed"/setup/{scripts,mcp/pytest/test_tools}
cp "$root"/scripts/setup_{esp_idf,docker,host_tools,pcb_tools,wifi_sniffer,github_ssh,github_token}.sh "$installed/setup/scripts/"
cp "$root/scripts/setup_linux_board.py" "$installed/setup/scripts/"
cp -r "$root"/scripts/{target_manual,vscode_target} "$installed/setup/scripts/"
cp "$root/requirements-pcb.txt" "$installed/setup/"
cp "$root/mcp/pytest/test_tools/boards.py" "$installed/setup/mcp/pytest/test_tools/"
echo "$commit" > "$installed/commit"
echo "$version" > "$installed/version"  # shown on the page of this server
echo "   $commit in $installed"

echo "3. Files"
python3 "$root/scripts/rename_ids.py" "$workspace" "$installed"  # names from before v0.17
python3 "$root/scripts/rename_settings.py" "$workspace"  # devices.toml and pytest.test_equipments.*.toml, until 0.25.2
if [[ -d "$workspace/result/no-board" && ! -e "$workspace/result/NoBoard" ]]; then  # its name until 0.25.2
    mv "$workspace/result/no-board" "$workspace/result/NoBoard"
fi
mkdir -p "$workspace/result/NoBoard"
config="$HOME/.config/lnxdev-mcp/target_boards.toml"
[[ -e "$config" || ! -e "${config%/*}/devices.toml" ]] || config="${config%/*}/devices.toml"  # settings of your own, at another place
if [[ -e "$config" ]]; then
    echo "   $config is kept."
else
    target="$workspace/mcp/configs/target_boards.toml"
    # The link of an earlier installation stays when somebody deletes the workspace, and is right again below.
    [[ ! -L "$config" || "$(readlink "$config")" == "$target" ]] \
        || fail "$config is a link to a file that does not exist: $(readlink "$config"). If you no longer need it: rm $config"
    if [[ ! -e "$target" ]]; then
        (umask 077; cp "$root/mcp/configs/target_boards.toml" "$target")
        escaped="$(printf '%s' "$workspace" | sed 's/[&|\\]/\\&/g')"  # these characters mean something to sed
        [[ -e "$workspace/mcp/configs/server.toml" ]] || (umask 077; sed "s|^workspace = .*|workspace = \"$escaped\"|" \
            "$root/mcp/configs/server.toml" > "$workspace/mcp/configs/server.toml")
    fi
    mkdir -p "$(dirname "$config")"
    ln -sfn "$target" "$config"
    echo "   Describe your boards in $target"
    [[ -d "$workspace/project-main" ]] || mkdir -p "$workspace/target_projects/hello"
fi
before="$HOME/.config/lnxdev-mcp/devices.toml"  # the link of an installation until 0.25.2, when its workspace is gone
[[ ! -L "$before" || -e "$before" ]] || rm "$before"
for file in "$root"/mcp/configs/test_equipments.*.toml; do
    target="$workspace/mcp/configs/${file##*/}"
    [[ -e "$target" ]] || { (umask 077; cp "$file" "$target"); echo "   Describe your instruments in $target"; }
done
# The files of mcp/ in the repository, without the source. A copy of each one is kept in $installed/files, which tells
# later whether somebody has changed the file on the server. Such a file is never replaced.
while IFS= read -r -d '' file; do
    name="${file#"$root"/mcp/}"
    [[ "$name" != configs/*.toml || "$name" == configs/examples/* ]] || continue  # copied above
    target="$workspace/mcp/$name"
    before="$installed/files/$name"
    mkdir -p "$(dirname "$target")" "$(dirname "$before")"
    if [[ ! -e "$target" ]]; then
        cp "$file" "$target"
        echo "   mcp/$name is new."
    elif cmp -s "$file" "$target"; then
        :
    elif [[ "$name" == configs/supported_list.txt ]] || cmp -s "$before" "$target"; then  # nobody has changed it
        cp "$file" "$target"
        echo "   mcp/$name is updated."
    else
        echo "   mcp/$name is kept, because it was changed on the server. It differs from the repository."
        continue
    fi
    cp "$file" "$before"
done < <(find "$root"/mcp/{configs,pipeline_runner,tools,pytest} -type f -not -path '*/__pycache__/*' \
    \( -not -path '*/pipeline_runner/*.py' -o -path '*/pipeline_runner/*/*.py' \) -print0 | sort -z)
# Tests that are no longer in the repository would use a CT_ID twice, and SKILL.md has replaced the README.md of the settings.
# A changed file is kept.
if [[ -d "$installed/files/pytest" && -d "$installed/files/configs" ]]; then
    while IFS= read -r -d '' before; do
        name="${before#"$installed/files/"}"
        target="$workspace/mcp/$name"
        [[ ! -e "$root/mcp/$name" ]] || continue
        if [[ ! -e "$target" ]] || cmp -s "$before" "$target"; then
            rm -f "$target" "$before"
            echo "   mcp/$name is removed, because it is no longer in the repository."
        else
            echo "   mcp/$name is kept, because it was changed on the server. The repository no longer has it."
        fi
    done < <(find "$installed"/files/{pytest,configs} -type f \( -path "$installed/files/pytest/*" -o -path "$installed/files/configs/examples/*" -o -name README.md \) -print0 | sort -z)
fi
# For a VS Code window that is opened on the workspace: the tasks, the settings that show the tests of the boards behind the
# flask symbol, the menu of Run and Debug, and the extensions that all of them need. They are always those of this version.
for name in tasks settings launch extensions; do
    file="$workspace/.vscode/$name.json" before="$installed/files/vscode-$name.json" new="$root/scripts/vscode_server/$name.json"
    if ! cmp -s "$new" "$file"; then
        echo "   .vscode/$name.json is written for VS Code on this server."
        if [[ -e "$file" ]] && ! cmp -s "$before" "$file"; then
            cp "$file" "$file.before-update"
            echo "      It was changed on the server: your file is now $name.json.before-update."
        fi
    fi
    mkdir -p "${file%/*}" "${before%/*}"
    cat "$new" > "$file"
    cat "$new" > "$before"
done
# The pipeline "PL-Sim_1-CI-CD-CT-MULTI-Hello-001" builds an example until there is a project.
hello="$workspace/target_projects/hello"
if [[ -d "$hello" && -z "$(ls -A "$hello")" ]]; then
    cp "$root"/target_projects/hello/{Makefile,hello.s} "$hello/"
    echo "   target_projects/hello has the example firmware. Put your projects next to it: lnxdev-cli project clone <address>"
fi
tokens="$HOME/.config/lnxdev-mcp"  # until v0.28.0 "github-token": now -host is for this server, and -target-<repository> for a project
if [[ -f "$tokens/github-token" && ! -e "$tokens/github-token-host" ]]; then
    mv "$tokens/github-token" "$tokens/github-token-host"
    echo "   ~/.config/lnxdev-mcp/github-token is now github-token-host."
fi
name=esp32-test-firmware  # until v0.28.0 "esp32": a project has the name of its repository
if [[ -d "$workspace/target_projects/esp32" && ! -e "$workspace/target_projects/$name" ]]; then
    mv "$workspace/target_projects/esp32" "$workspace/target_projects/$name"
    rm -rf "$workspace/target_projects/$name"/build-{board,s3,sim}  # CMake keeps the old path in them; the next build makes them again
    [[ ! -d "$workspace/target_projects/patch/esp32" ]] || mv "$workspace/target_projects/patch/esp32" "$workspace/target_projects/patch/$name"
    [[ ! -f "$workspace/target_projects/patch/PATCHES.md" ]] || sed -i "s/^| esp32 | \(\[[^]]*\](\)esp32\//| $name | \1$name\//" "$workspace/target_projects/patch/PATCHES.md"
    [[ ! -f "$workspace/target_tools/esp32.toml" || -e "$workspace/target_tools/$name.toml" ]] || mv "$workspace/target_tools/esp32.toml" "$workspace/target_tools/$name.toml"
    find "$workspace/result" \( -path '*/bugs/*/bug.json' -o -path '*/patches/*/patch.json' \) -exec sed -i "s/^  \"project\": \"esp32\"/  \"project\": \"$name\"/" {} +
    echo "   target_projects/esp32 is now target_projects/$name, with its patches and its file in target_tools."
fi
esp32="$workspace/target_projects/esp32-test-firmware"
if [[ ! -e "$esp32" ]]; then
    mkdir -p "$esp32"
    cp -r "$root/target_projects/esp32-test-firmware/." "$esp32/"
    echo "   target_projects/esp32-test-firmware has the firmware of the ESP32, the ESP32-S3, and the virtual ESP32."
fi
mkdir -p "$workspace/target_reference"  # designs of other companies, such as those of TI and Espressif: lnxdev-cli install boards
for old in "$workspace"/mcp/tools/boards/*; do  # their folder until v0.21.0
    if [[ -e "$old" && ! -e "$workspace/target_reference/${old##*/}" ]]; then
        mv "$old" "$workspace/target_reference/"
        echo "   mcp/tools/boards/${old##*/} is now in target_reference."
    fi
done
rmdir "$workspace/mcp/tools/boards" 2>/dev/null || true  # only when it is empty
for name in wifisniffer linux-arm64; do  # the same: they run on a board, so they are no tools
    if [[ -d "$workspace/mcp/tools/$name" && ! -e "$workspace/target_projects/$name" ]]; then
        mv "$workspace/mcp/tools/$name" "$workspace/target_projects/$name"
        echo "   mcp/tools/$name is now target_projects/$name."
    fi
done
cp "$root/target_reference/README.md" "$workspace/target_reference/"
mkdir -p "$workspace/target_tools"  # the cross compilers, and for each project a file with their paths
mkdir -p "$workspace/target_dockers"  # the Dockerfiles of the projects that are built in a container
for name in mcp target_projects target_tools target_dockers target_reference; do cp "$root/$name/SKILL.md" "$workspace/$name/"; done  # how agents use them
for file in "$root"/target_tools/*.toml; do
    target="$workspace/target_tools/${file##*/}"
    [[ -e "$target" || ! -d "$workspace/target_projects/$(basename "$file" .toml)" ]] || cp "$file" "$target"
done
for file in "$workspace"/target_dockers/Dockerfile.*; do  # until 0.24.2 the name had no version
    [[ "$file" =~ /Dockerfile\.([A-Za-z0-9_-]+)$ ]] || continue
    name="${BASH_REMATCH[1]}"
    version="$(sed -nE 's/^# *image: *[^ ]+:([0-9.]+) *$/\1/p' "$file" | head -1)"
    [[ -n "$version" ]] || { echo "   $file needs a version, such as Dockerfile.target.$name.1.0, and is not used."; continue; }
    [[ "$name" == host ]] && name=host.tools || name="target.$name"
    mv -n "$file" "$workspace/target_dockers/Dockerfile.$name.$version"
done
cp "$root/target_dockers/versions.txt" "$workspace/target_dockers/"
for file in "$root"/target_dockers/Dockerfile.*; do  # yours is never replaced
    target="$workspace/target_dockers/${file##*/}"
    [[ -e "$target" ]] || cp "$file" "$target"
done
if ! grep -qE '^target_projects *=' "$workspace/mcp/configs/server.toml" 2>/dev/null; then
    echo "   This server has one project. For several, see Target Projects in the manual: target_projects in [folders] of server.toml."
fi
"$bin/lnxdev-cli" list >/dev/null || fail "correct $config first."

echo "4. Main MCP"
if ! $service; then
    echo "   Start it with: $bin/lnxdev-main_mcp serve"
elif ! systemctl --user show-environment >/dev/null 2>&1; then
    echo "   systemd is not available for this account, so start it yourself and keep it running:"
    echo "   $bin/lnxdev-main_mcp serve"
else
    units="$HOME/.config/systemd/user"
    mkdir -p "$units"
    sed "s|@INSTALLED@|$installed|" "$root/scripts/lnxdev-main_mcp.service" > "$units/lnxdev-main_mcp.service"
    systemctl --user daemon-reload
    systemctl --user enable --quiet lnxdev-main_mcp
    systemctl --user restart lnxdev-main_mcp
    [[ "$(loginctl show-user "$(id -un)" -P Linger 2>/dev/null)" == yes ]] || loginctl enable-linger 2>/dev/null \
        || echo "   It stops when you log out. To keep it running: sudo loginctl enable-linger $USER"
    "$bin/lnxdev-cli" status | sed 's/^/   /'
fi

echo "5. Checklist"
"$bin/lnxdev-cli" config --check | sed 's/^/   /'

cat <<MSG

Ready. Connect the agents, replacing dev-server with your SSH host:

  claude mcp add lnxdev -- ssh -T dev-server $bin/lnxdev-agent_mcp
  codex mcp add lnxdev -- ssh -T dev-server $bin/lnxdev-agent_mcp
MSG
