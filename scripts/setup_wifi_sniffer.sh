#!/bin/bash
# Get the source of the Wi-Fi sniffer, a firmware for an ESP32-S3, into target_projects of the workspace. No sudo, nothing in the system.
# Run it on the server:  lnxdev-cli install wifi-sniffer
# It never writes to a board: that replaces the firmware there, so a person decides it.
set -euo pipefail

workspace="${WORKSPACE:-$HOME/workspace}"
folder="$workspace/target_projects/wifisniffer"
[[ -d "$workspace/mcp/tools" ]] || { echo "$workspace does not exist. Install the server first." >&2; exit 1; }
if [[ ! -d "$folder/.git" ]]; then
    mkdir -p "$workspace/target_projects"
    git clone --quiet --depth 1 https://github.com/JeonghunLee/wifisniffer.git "$folder.new"
    mv "$folder.new" "$folder"
fi
cat <<MSG
The source is in $folder
To build it and write it to an ESP32-S3, which replaces the firmware there (needs: lnxdev-cli install esp-idf):
  cd $folder && $workspace/target_tools/esp-idf-tools/bin/idf.py -p <port UART of the board> build flash
Then describe the sniffer in mcp/configs/pytest.test_equipments.wifi_sniffer.toml
MSG
