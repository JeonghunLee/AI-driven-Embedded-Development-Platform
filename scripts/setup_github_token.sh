#!/usr/bin/env bash
# Register a GitHub token on the Linux development server. Safe to run again, also to renew a token.
#   setup_github_token.sh host [OWNER/REPOSITORY]    this platform: issues and results
#   setup_github_token.sh target [FOLDER]            one project in target_projects/: its push
# The token is tried first, and saved only if GitHub accepts it. It is never shown, and is no argument of a command.
set -euo pipefail

fail() { echo "Error: $*" >&2; exit 1; }
folder="$HOME/.config/lnxdev-mcp"

repository_of() {  # the OWNER/REPOSITORY of an address
    sed -nE 's#^(https://([^/@]*@)?github\.com/|git@github\.com:|ssh://git@github\.com/)([^/]+/[^/]+)/?$#\3#p' <<< "$1" | sed 's/\.git$//'
}

case "${1:-}" in
    host)
        repository="${2:-}"
        settings="$HOME/workspace/mcp/configs/server.toml"
        if [[ -z "$repository" && -f "$settings" ]]; then
            repository="$(python3 -c 'import sys, tomllib
data = tomllib.load(open(sys.argv[1], "rb"))
print(next((data[name]["repository"] for name in ("issues", "db_branch") if data.get(name, {}).get("repository")), ""))' "$settings")"
        fi
        [[ -n "$repository" ]] || read -rp "Repository of this platform, OWNER/REPOSITORY: " repository
        file="$folder/github-token-host"
        rights="Issues: Read and write. Contents: Read and write, for the results"
        ;;
    target)
        cd "${2:-.}"
        origin="$(git remote get-url origin 2>/dev/null)" || fail "$PWD is not a clone of a GitHub repository. Clone your project there first: git clone <address> $PWD"
        repository="$(repository_of "$origin")"
        [[ -n "$repository" ]] || fail "origin is not a GitHub repository."
        git rev-parse --verify --quiet HEAD >/dev/null || fail "$PWD has no commit yet."
        file="$folder/github-token-target-${repository##*/}"
        rights="Contents: Read and write"
        ;;
    *) sed -n '2,5s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
[[ "$repository" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || fail "'$repository' is not OWNER/REPOSITORY."
url="https://github.com/$repository.git"

can_push() {  # changes nothing on GitHub; the token goes through the environment, which other accounts cannot see
    GIT_TERMINAL_PROMPT=0 GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0="" \
        GIT_CONFIG_KEY_1=http.https://github.com/.extraHeader \
        GIT_CONFIG_VALUE_1="Authorization: Basic $(printf 'x-access-token:%s' "$1" | base64 -w0)" \
        git push --quiet --dry-run "$url" HEAD:refs/heads/token-check
}
can_read_issues() {
    local answer
    answer="$(printf 'Authorization: Bearer %s' "$1" | curl -s -o /dev/null -w '%{http_code}' -H @- "https://api.github.com/repos/$repository/issues?per_page=1")" || true
    [[ "$answer" == 200 ]] || { echo "GitHub answers $answer." >&2; return 1; }
}
works() { if [[ "$mode" == host ]]; then can_read_issues "$1"; else can_push "$1"; fi; }
mode="$1"

cat <<MSG

Create a token for $repository:
  https://github.com/settings/personal-access-tokens/new

  Repository access   Only select repositories: only $repository
  Permissions         $rights

MSG
saved=""
if [[ -s "$file" ]]; then
    saved="$(< "$file")"
    if works "$saved" 2>/dev/null; then echo "The saved token works. Press Enter to keep it, or paste a new one."; else echo "The saved token does not work any more."; fi
fi
read -rsp "Token, it is not shown: " token || true
echo
token="${token//[[:space:]]/}"
token="${token:-$saved}"
[[ -n "$token" ]] || fail "no token was entered. Nothing has changed."
[[ "$token" =~ ^[A-Za-z0-9_]+$ ]] || fail "this is not a token of GitHub. Nothing has changed."
works "$token" || fail "GitHub does not accept this token for $repository. Nothing has changed. It needs: $rights."

mkdir -p -m 700 "$folder"
new="$(mktemp "$file.XXXXXX")"  # mktemp gives it the mode 600
trap 'rm -f "$new"' EXIT
printf '%s\n' "$token" > "$new"
mv "$new" "$file"

if [[ "$mode" == host ]]; then
    echo "Done: the token is in $file. The first issue or result shows whether it may also write."
else
    [[ "$origin" == https://* ]] || git remote set-url origin "$url"
    helper="credential.https://github.com.helper"  # only for GitHub: other settings of this project stay
    git config --replace-all "$helper" ""  # no login of another place comes first
    git config --add "$helper" "!f() { echo username=x-access-token; echo \"password=\$(cat ~/.config/lnxdev-mcp/${file##*/})\"; }; f"
    echo "Done: the token is in $file. The server and your own 'git push' in $PWD can push to $repository."
fi
