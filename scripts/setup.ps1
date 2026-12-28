# Install the project into .venv on a Windows PC, for the documents and for editing. Safe to run again, also after
# the folder was renamed: .venv is made new each time. The tests run on Linux, with scripts/setup.sh.
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root ".venv"
$python = Join-Path $venv "Scripts\python.exe"
Set-Location -LiteralPath $root

# In a terminal with an active .venv, "python" is the one inside .venv, which cannot delete itself.
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    Write-Host "Error: the Python launcher 'py' is not installed. Install Python 3.11 or later from python.org."
    exit 1
}
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: Python 3.11 or later is required."
    exit 1
}

# Windows does not delete a running program: stop before .venv is half deleted.
$users = @(Get-CimInstance Win32_Process | Where-Object {
    $_.ExecutablePath -and $_.ExecutablePath.StartsWith("$venv\", [StringComparison]::OrdinalIgnoreCase)
})
if ($users.Count -gt 0) {
    Write-Host "Error: these programs use .venv. Close them, for example the task 'This: Mkdocs: Serve 8000', and run again."
    $users | ForEach-Object { Write-Host "  $($_.ProcessId)  $($_.CommandLine)" }
    exit 1
}

Write-Host "Creating .venv"
py -3 -m venv --clear $venv
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: .venv was not created."
    exit 1
}

& $python -m pip install --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    Write-Host "Error: the packages were not installed."
    exit 1
}
Write-Host "Done: .venv is ready. The tests were not run, they need Linux: bash scripts/setup.sh"
