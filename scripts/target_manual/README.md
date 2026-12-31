# Target Board Manual Template

This small MkDocs site is the manual for one target board. It covers the board, its connections, its tests, and its results.

## Use the Template

Run `lnxdev-cli project manual [BOARD_ID]` to copy the template and fill in the board settings, or follow these steps by hand.

A generated manual includes **Manual: Preview** and **Manual: Build** when you open its folder in VS Code.

1. Copy `scripts/target_manual/` into your board project as `target_projects/{PROJECT}/manual`.
2. Open `manual` in VS Code. Use **Search and Replace** across the folder for values shared by all pages. Replace each `{VALUE}`, `{VERSION}`, and `{LINK}` in context. Use the actual ID for each test, run, bug, and patch row.
3. Delete the examples and anything your board does not have. Check the diagrams, tables, and commands against your board. If you remove a page, remove its menu entry in `mkdocs.yml` and links to it.
4. In a Linux terminal opened in `manual`, create the virtual environment and preview the site.

    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    mkdocs serve
    ```

    Open <http://127.0.0.1:8000>.

## Publish on GitHub Pages

This is optional. **The site is public, on most plans also if the repository is private.** Look for internal addresses, account names, serial numbers, and designs of other companies first.

1. Copy `github_pages.yaml` to `.github/workflows/github_pages.yaml` in the root of the board repository. It expects this folder at `manual/`.
2. On GitHub, open **Settings > Pages**, and set **Source** to **GitHub Actions**.
3. Push both to the default branch. Then start **Actions > Publish the manual on GitHub Pages > Run workflow**. It never starts by itself.

## Placeholders

The examples describe ESP32 settings from the platform. Use the values from your own board.

| Placeholder | Replace with | Example |
|---|---|---|
| `{TARGET_NAME}` | Board name shown to readers | ESP32 (example) |
| `{BOARD_ID}` | Full board ID | `BD-ESP32` (example) |
| `{BOARD}` | Board ID without `BD-` | `ESP32` (example) |
| `{PROJECT}` | Project folder name | `esp32-test-firmware` (example) |
| `{REPOSITORY}` | Public URL of the board repository | |
| `{HW_ID}` | ID of one hardware design revision | |
| `{SOC}` | System-on-chip name | ESP32 (example) |
| `{CI_ID}` | Build ID | `CI-ESP32-001` (example) |
| `{CD_ID}` | Flash or deploy ID | `CD-ESP32-001` (example) |
| `{CT_ID}` | Test ID | `CT-UART-001` (example ID, check board support) |
| `{PIPELINE_ID}` | Pipeline ID | |
| `{RUN_ID}` | ID of a recorded run | |
| `{BUG_ID}` | ID of a recorded bug | |
| `{PATCH_ID}` | ID of a recorded patch | |
| `{DATE}` | Recorded date | |
| `{VALUE}` | Value for this field, such as a pin, limit, count, or commit | |
| `{VERSION}` | Revision or version for this field | ESP-IDF `6.1.1` (example SDK version) |
| `{LINK}` | Public source or artifact URL, shown as text until filled in | |

## Pages

Start with the overview and use the result pages to record your own runs.

| Page | What it covers |
|---|---|
| [Getting Started](docs/index.md) | Board at a glance and first tasks |
| [Target Information](docs/target-information.md) | Parts, pins, and design documents |
| [Target Environment](docs/target-environment.md) | Tools, settings, and the build |
| [Host and Target Connection](docs/host-target-connection.md) | Wiring, host settings, and connection checks |
| [Target Framework](docs/target-framework.md) | Layers and main parts of the firmware, written by an AI agent |
| [Source Structure](docs/source-structure.md) | Folders and files now, written by the local LLM |
| [Test Configuration](docs/test-configuration.md) | Tests, equipment, pipelines, and limits |
| [Test Execution](docs/test-execution.md) | How to run tests and handle a failure |
| [Summary](docs/summary.md) | Latest results, open bugs, and patch states |
| [Test Reports](docs/test-reports.md) | Forms for a run, its bug, and its patch |

## License

This template has the MIT-0 license, so your manual keeps your own one.
