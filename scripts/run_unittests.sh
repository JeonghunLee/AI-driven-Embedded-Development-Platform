#!/usr/bin/env bash
# Run the unit tests side by side, and let the local LLM of this server explain what has failed. scripts/run_unittests.py starts it.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
base="$HOME/.cache/lnxdev-mcp/unittest" installed="$HOME/.local/share/lnxdev-mcp/bin/python"
log="$base/pytest.log" needs="$(cat requirements.txt pyproject.toml | sha256sum)"

if [[ "$(cat "$base/needs" 2>/dev/null)" != "$needs" ]]; then
    echo "Installing the Python packages of the tests"
    python3 -m venv --clear "$base/venv"
    PIP_CACHE_DIR="$base/pip" "$base/venv/bin/python" -m pip install --quiet --disable-pip-version-check -r requirements.txt
    echo "$needs" > "$base/needs"
fi

(($#)) || set -- mcp/unittest/test_install.py mcp/unittest  # its tests need minutes: they begin first, side by side
workers=$(($(nproc) > 3 ? $(nproc) - 2 : 1))
echo "Running the tests, $workers at the same time"
code=0
# An own HOME: the tests must not see the settings of the installed server
HOME="$base/home" PIP_CACHE_DIR="$base/pip" "$base/venv/bin/python" -m pytest -q -rf --tb=short -p no:cacheprovider -n "$workers" --dist load --maxschedchunk 1 "$@" 2>&1 | tee "$log" || code=$?
if ((code == 1)) && [[ -x "$installed" ]]; then
    printf '\nThe local LLM reads the errors. Its answer can be wrong:\n\n'
    (cd / && "$installed" "$base/source/scripts/explain_failures.py" "$log") || true
fi
exit "$code"
