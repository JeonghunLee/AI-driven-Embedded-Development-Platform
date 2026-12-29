#!/bin/bash
# Start Docker for this account only, without the rights of root ("rootless"), so that a CI_ID can build in a container.
# Run it on the server:  lnxdev-cli install docker
# Only the packages of Ubuntu need sudo, which asks for your password. Without a terminal, the commands are only shown.
set -euo pipefail

version=docker-v29.1.3 checksum=8eb00d61b5e78ffc0dcd628f056389b5859cc61d6fe3ce17b4a3a4b08143c8a5
start="$HOME/.local/bin/dockerd-rootless.sh"  # Ubuntu does not have it
unit="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/docker.service"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
socket="unix://$XDG_RUNTIME_DIR/docker.sock"

for program in dockerd newuidmap rootlesskit slirp4netns docker; do
    command -v "$program" >/dev/null || PATH="$PATH:/usr/sbin" command -v "$program" >/dev/null || missing=1
done
used=""; systemctl is-active --quiet docker.service docker.socket && used=1  # it was there before: others may work with it
if [[ -n "${missing:-}" ]] || ! docker buildx version >/dev/null 2>&1; then
    packages="docker.io docker-buildx uidmap rootlesskit slirp4netns"
    if [[ ! -t 0 ]]; then
        echo "Install the packages first, then run this again:" >&2
        echo "  sudo apt-get install -y --no-install-recommends $packages" >&2
        [[ -n "$used" ]] || echo "  sudo systemctl disable --now docker.service docker.socket     # the one for root is not needed" >&2
        exit 1
    fi
    sudo apt-get install -y --no-install-recommends $packages
    [[ -n "$used" ]] || sudo systemctl disable --now docker.service docker.socket  # the one for root is not needed
fi
if docker version >/dev/null 2>&1; then
    echo "Docker already works for this account."
    exit 0
fi
systemctl --user show-environment >/dev/null 2>&1 || { echo "This account has no systemd user service. Log in through SSH, and try again." >&2; exit 1; }

mkdir -p "${start%/*}" "${unit%/*}"
curl -fsSL "https://raw.githubusercontent.com/moby/moby/$version/contrib/dockerd-rootless.sh" -o "$start.new"
echo "$checksum  $start.new" | sha256sum --check --quiet
chmod 755 "$start.new" && mv "$start.new" "$start"
if [[ ! -e "$unit" ]]; then
    cat > "$unit" <<UNIT
[Unit]
Description=Docker of this account, without the rights of root

[Service]
Environment=PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=$start
Restart=always
RestartSec=2
Type=notify
NotifyAccess=all
KillMode=mixed
Delegate=yes
LimitNOFILE=infinity
TasksMax=infinity

[Install]
WantedBy=default.target
UNIT
fi
systemctl --user daemon-reload
systemctl --user enable --now docker.service
docker context inspect rootless >/dev/null 2>&1 || docker context create rootless --docker "host=$socket" >/dev/null
docker context use rootless >/dev/null
for _ in {1..20}; do docker version >/dev/null 2>&1 && break; sleep 0.5; done
docker version >/dev/null || { echo "Docker does not start. See: journalctl --user -u docker" >&2; exit 1; }
echo "Docker works for this account. To put images on Docker Hub, run once: docker login"
