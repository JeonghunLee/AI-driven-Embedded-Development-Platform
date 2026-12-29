#!/usr/bin/env bash
# Let KiCad, ngspice, and Gerbv run in Docker: small files in mcp/tools start them in one container that stays. No sudo.
# Without Docker, the same files start the programs of Ubuntu.
set -euo pipefail

workspace="${WORKSPACE:-$HOME/workspace}"
tools="$workspace/mcp/tools"
programs=(kicad-cli ngspice gerbv)
[[ -d "$tools" ]] || { echo "$workspace does not exist. Install the server first." >&2; exit 1; }

file="$(ls -v "$workspace"/target_dockers/Dockerfile.host.tools.* 2>/dev/null | tail -n 1)"
[[ -n "$file" ]] || { echo "There is no Dockerfile.host.tools.<version> in $workspace/target_dockers." >&2; exit 1; }
docker version >/dev/null 2>&1 || { echo "Docker does not run. Install it with: lnxdev-cli install docker" >&2; exit 1; }
image="$(sed -n 's/^# *image: *//p' "$file" | head -n 1)"
docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image" || docker build --tag "$image" --file "$file" "$workspace/target_dockers"

cat > "$tools/host-tool.new" <<'TOOL'
#!/bin/sh
# Made by lnxdev-cli install host-tools. Starts the program with the name of this file in the container of the newest
# target_dockers/Dockerfile.host.tools.<version>. When Docker does not run, or the folder is not in the container: the program of Ubuntu.
name=${0##*/}
tools=$(dirname "$(readlink -f "$0")")
workspace=${tools%/mcp/tools}
here=$(pwd -P)
file=$(ls -v "$workspace"/target_dockers/Dockerfile.host.tools.* 2>/dev/null | tail -n 1)
container=lnxdev-host-tools-${file##*.host.tools.}

runs() { [ "$(docker container inspect --format '{{.State.Running}}' "$container" 2>/dev/null)" = true ]; }
start() {
    docker start "$container" >/dev/null 2>&1 && return
    # without a network, and it sees only the workspace and the temporary files
    docker run --detach --init --pull never --name "$container" --label lnxdev.host=tools --restart unless-stopped --network none \
        --volume "$workspace:$workspace" --volume /tmp:/tmp "$(sed -n 's/^# *image: *//p' "$file" | head -n 1)" sleep infinity >/dev/null 2>&1
}

case "$here/" in "$workspace"/* | /tmp/*) inside=yes ;; *) inside= ;; esac
if [ "$inside" ] && [ "$file" ] && { runs || start || runs; }; then  # another job may have started it at the same moment
    given=$(env | sed -n 's/^\(KICAD[A-Z0-9_]*\|SPICE[A-Za-z_]*\)=.*/--env \1/p')  # only names, and docker takes their values
    # for the Docker log of the run, if a pipeline or a test has started it
    [ -z "${RUN_PREFIX:-}" ] || echo "$(date '+%Y-%m-%d %H:%M:%S')  $container  $(sed -n 's/^# *image: *//p' "$file" | head -n 1)  $name $*  started" >> "$RUN_PREFIX-log-docker.log" 2>/dev/null
    exec docker exec --interactive $given --workdir "$here" "$container" timeout --kill-after 5 3600 "$name" "$@"
fi
IFS=:
for folder in $PATH /usr/bin; do
    [ "$folder" -ef "$tools" ] || [ ! -x "$folder/$name" ] || exec "$folder/$name" "$@"
done
echo "$name: Docker does not run (systemctl --user restart docker), and $name of Ubuntu is not installed, which is an option: lnxdev-cli config --check --install" >&2
exit 127
TOOL
chmod 755 "$tools/host-tool.new"
mv "$tools/host-tool.new" "$tools/host-tool"
for name in "${programs[@]}"; do
    ln -sfn host-tool "$tools/$name"
done
# always a new container: the old one has another version, or the folder of an earlier workspace
old="$(docker ps --all --quiet --filter label=lnxdev.host=tools)"
[[ -z "$old" ]] || docker rm --force $old >/dev/null
cd "$tools"
for name in "${programs[@]}"; do
    option=--version
    [[ "$name" != kicad-cli ]] || option=version
    echo "   $name: $("./$name" "$option" 2>&1 | grep -m 1 '[0-9]' || true)"
done
docker ps --filter label=lnxdev.host=tools --format '   They run in the container {{.Names}}, from {{.Image}}.' | grep . || { echo "The container has not started: docker logs of lnxdev-host-tools" >&2; exit 1; }
