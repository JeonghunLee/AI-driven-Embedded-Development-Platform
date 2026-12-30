---
name: write-docs
description: "How to write a page of the MkDocs site in docs/, so that every page looks and reads the same: layout, headings, boxes, tables, tabs, and Mermaid pictures. Use it before you add, change, rename, or split a page."
---

# Write the Documents

1. **Look at a similar page**, and copy its form. The rules are below.
2. **Give the page its name:** the menu in `mkdocs.yml`, the title, and the file are the same, or nearly. After renaming, add the old name to `scripts/site_pages.py`.
3. **Mark what does not exist yet** as **Planned**. Write only what the source really does.
4. **Look at the page in the browser**, also at its pictures.
5. **Check it:** `python -m mkdocs build --strict` and `python scripts/check_docs.py`.

Several pages, such as `docs/index.md` and `docs/tools/main-mcp.md`, include sections of `README.md`: edit those in `README.md` (see [Links and structure](#links-and-structure)).

---

## Page layout

Every page follows this order:

```markdown
# Page Title

<br/>

!!! abstract "Page Title"
    One to three sentences: what this page covers and where to go next.
    [Related page](path.md) · [Other page](path.md)

(optional overview diagram)

## Section

<br/>

Content…
```

| Rule | Example |
|---|---|
| Start with `# Title`, then `<br/>`, then one `!!! abstract` box | See every page in `docs/` |
| Put `<br/>` on its own line after each `##` heading | `## Install` → blank line → `<br/>` |
| Never put a table directly below a heading, also below `###` and `####`: first a sentence that explains it, or at least `<br/>` | `### Find Them` → sentence → table |
| Put the most-used content first, reference material last | Usage → Configuration → Troubleshooting → Structure |
| End with links to the next pages, or a `!!! success` box for results | `!!! success "Next"` |

---

## Headings

**On this page**, the menu on the right, must be visible as a whole on one screen, without scrolling. It is the summary of the page:

- **At most 15 entries**, better about ten: `##` and `###` together; `scripts/check_docs.py` counts them. `####` is for details: links reach it, but the menu does not show it.
- **In levels:** `##` is a step or a topic, in the order in which the reader needs it; `###` is a part of it. **At most 7 `##`**: put more topics into groups, such as `## GitHub` with `### gh`. `scripts/check_docs.py` counts them.
- **Short titles:** one to four words, such as `## Install`, `### Permissions`.
- **Too long?** Things of the same kind become tabs (`===`), details a closed box (`???`), and a topic of its own a new page.

### Tabs instead of repeated headings

If three or more headings have the same kind of content, such as one table for each kind of result, board, or tool, **use tabs**. The menu then has one entry instead of many, and the reader selects what is needed:

```markdown
## Results

Select a kind of result:

=== "Pipeline Results"

    | Date | PIPELINE_ID | Result |
    |---|---|---|

=== "CI/CD Results"

    | Date | CI_ID or CD_ID | Result |
    |---|---|---|
```

- One sentence above says what to select. At most about seven tabs with short names, so that they fit in one row.
- Do not use tabs for steps that the reader does one after another, or for a part that other pages link to: a tab has no link.

### Names

| Rule | Correct | Wrong |
|---|---|---|
| The menu on the left, the title, and the file have the same name, so that people know the page from its address. If that is not possible, the file has words of the title. Only `index.md`, the `Overview` of a group, and the pages of the group **VS Code** differ, which do not repeat its name: `Tasks` for `VS Code Tasks` | `- Tool Installation: tool-installation.md` with `# Tool Installation`; `ci.md` for `Continuous Integration (CI)` | `mcp-server.md` for `Linux Server Setup` |
| After renaming a file, add its old name to `scripts/site_pages.py`, so that old links still work | `"setup-github": "github-docker-setup"` | - |
| Never write numbers in headings; the site numbers them | `## Tasks` | `## 1. Tasks` |
| Link to anchors without a number | `linux-server-setup.md#install` | `linux-server-setup.md#1-install` |
| Do not rename a heading that other pages link to without updating those links | `#connect-an-agent`, `#lock-rules` | — |
| Avoid two identical headings on one page; their anchors collide | `### Install QEMU`, `### Install Python` | `### Install` twice |

Before renaming a heading, search for links to it:

```bash
grep -rn "page.md#old-anchor" docs README.md AGENTS.md
```

---

## Admonitions

**Keep a page short, and show what is important:** what the reader must do is open, and a `!!! danger "Important"` marks what must not go wrong. **Why it is so** belongs into a closed box, such as `??? question "Why a token is needed"`, never into a heading of its own.

**Use many boxes** instead of plain paragraphs. Indent the body by 4 spaces. When a box gets long, close it:

**The title of a closed box is always `<short title>: <short description>`**, such as `??? note "mcp/configs [folders]: where the server finds its folders"`. The reader decides by it whether to open the box; `check_docs.py` looks for the `:`. **What the reader must not miss is never in a closed box: use `!!!`**, for example a danger, a secret, or a step that is needed.

| Write | The reader sees | For |
|---|---|---|
| `!!!` | Always open | What is short, or must be read: summary, warning |
| **`???`** | Only the title; a click opens it | **More than 12 lines**: details, logs, examples. A long table gets [a button](#long-tables) instead |
| `???+` | Open; a click closes it | Long, but needed at first |

`abstract`, `warning`, `danger`, and "How to read the picture" always stay open. The title of a closed box must say what is in it.

| Type | Use for | Example title |
|---|---|---|
| `!!! abstract` | Page summary, once at the top | `"Device Locks"` |
| `!!! info` | Background, how something works | `"Available now"` |
| `!!! note` | Small facts and exceptions | `"Limits of emulation"` |
| `!!! tip` | Shortcuts, recommended next step | `"Update"` |
| `!!! warning` | Preconditions, things that fail | `"Requirements"` |
| `!!! danger` | Hardware or safety risk | `"Tools that change device state"` |
| `!!! success` | Results and outcomes | `"Next"` |
| `??? example` | Collapsible long source: JSON files, full trees, schemas | `"Source: .vscode/tasks.json"` |
| `??? info`, `??? question`, ... | Every explanation on a result page, `docs/tests/` | `"Terms: the words on this page"` |

```markdown
!!! warning "Requirements"
    Install QEMU before using the virtual board.

??? example "Source: .vscode/settings.json"

    ```json
    { ... }
    ```
```

Explain a topic or a picture with boxes, in this order:

1. `!!! info "Terms"`: what the words mean.
2. `??? question "Importance: why you need this"`, closed, or `!!! warning` if a mistake is dangerous: what goes wrong otherwise.
3. The picture or the steps, with a table of what to do or check. Put a picture into the box that explains it.

Every screen capture needs all of this:

| Rule | Reason |
|---|---|
| **A box with a table** "On the screen / Meaning" below the picture | A picture alone does not explain itself |
| Alternative text that tells what is on it | For search and for readers who cannot see it |
| Real output only; say so if colors were added | Invented screens become wrong instructions |
| The way to this screen above the picture, with arrows: **Settings → Pages → Source** | The reader has to find it first |
| No account, host name, IP address, serial number, or token | The site is public |
| Pictures of the pages in `docs/tests/` are in `docs/tests/imgs/`, all others in `docs/imgs/` | The site takes the result pages, their pictures, `1_basic.css`, and `hw_ids.toml` from `main`, and the rest from the latest tag |

**`!!!` works only in MkDocs.** GitHub shows it as plain text. In issues, comments, pull requests, releases, and `README.md`, use tables and headings, or the boxes of GitHub:

```markdown
> [!WARNING]
> Text of the box
```

| Rule | Reason |
|---|---|
| Always give a short title in quotes | The title is what readers scan |
| Keep each box to one topic | Several small boxes read better than one long box |
| **Begin the title of a box with what it is about**, then `:` and the message: `!!! warning "Size of the model: only 6 GB was tried"`. Fixed titles such as "Next", "Terms", and "How to read the picture" stay | The title alone tells the reader where to look, also when the box is closed |
| **Put a box, `!!!` and `???`, directly above what it is about**: the table, the list, or the steps, and below the heading | Below it, nobody reads it. Only the explanation of a picture is below it, and in `docs/tests/` the result comes first |
| Tables and lists may go inside a box | Indent them by 4 spaces like any other body text |
| In `docs/tests/`, close every explanation with `???`; only `abstract`, `warning`, and `danger` stay open | The reader comes for the results, and opens a box with a click on its title |
| Begin a table of results with `Date, Total Time`, with the GitHub issue in the same cell if there is one, and sort it by this date | The newest result is what the reader looks for |
| Write a command that the reader types as a ```` ```bash ```` block, not in a sentence or a table | A block has a button to copy it |
| Name only the `DB Branch`, not the server, and put `Log, JSON` into the last column | Each server has its own branch, and **All Servers** says which one. Fewer columns fit on the page. The tables of patches have their logs in **Patch Information** instead |
| Keep a table **Statistics** simple: Date, `BOARD_ID`, the ID, Mode, **Result (Test Count)**, DB Branch | **Result** has the result of the newest job, and below it the count: the passed runs of all runs, such as `passed` and `8 / 9 passed`. Never show the runs that have failed instead. **The width decides: one line in each cell, and two or three when the table gets too wide**, such as `passed` above `8 / 9 passed`, or one ID in each line. For more, make another column or a link. All tables have the same width by the style sheet: do not set one. GitHub Issue and Local each have their own one, and never count together. Only the ID leads to a result; logs and JSON are in the other tables |
| In `docs/tests/`, the tables come first, and the explanations below them | The result must be visible without scrolling past a text |

---

## Tables

| Rule | Example |
|---|---|
| Prefer a table to a list of commands with one-line captions | `\| Goal \| Command \| VS Code \|` |
| Add a VS Code column when a Task or Run and Debug entry does the same job | `Firmware: Build Examples` |
| Put each name in backticks: files, commands, Tasks, flags | `` `get_devices` `` |
| Bold the one row the reader most likely needs | `\| **Install the server and connect an agent** \| … \|` |

---

## Code blocks

| Rule | Example |
|---|---|
| Always set a language | ` ```bash `, ` ```toml `, ` ```json `, ` ```text ` |
| Write commands for Linux (bash) | `python3 -m venv .venv` |
| Show alternatives for the same step as content tabs | `=== "Claude Code (SSH)"` / `=== "Codex (SSH)"` |
| Number multi-step procedures, with the command under each step | `1. Select the OS.` + indented code block |
| Keep embedded copies of config files identical to the real file | Copy `mcp/configs/target_boards.toml` again after it changes |

```markdown
=== "Claude Code (SSH)"

    1. Register the server.

        ```bash
        claude mcp add lnxdev -- ssh -T dev-server .local/bin/lnxdev-agent_mcp
        ```

=== "Codex (SSH)"

    1. Register the server.

        ```bash
        codex mcp add lnxdev -- ssh -T dev-server .local/bin/lnxdev-agent_mcp
        ```
```

---

## Mermaid diagrams

Draw flows with Mermaid, not with `↓` text arrows. There are three types; choose one before drawing.

| | General diagram | Functional diagram |
|---|---|---|
| Shows | One flow, from start to result | How the functions of a system are grouped and connected |
| Use for | The overview at the top of a page | System architecture, or several components with their own parts |
| Direction | `flowchart LR` | `flowchart TD` |
| Layout | Default, no header | ELK header: groups, and lines with round corners |
| `subgraph` | From about seven nodes | One for each functional group |
| Classes | `entry`, `result`, `focus` | The same three, `mcp`, `native`, `testing`, and `target` |
| Example | `docs/tools/device-locks.md` | `architecture` section of `README.md` |

The third type is the **area diagram**: one area of the functional diagram, drawn alone. It has the ELK header, the classes, and the colored groups of the functional diagram, but `flowchart LR` and at most about 15 nodes. Examples are in `docs/index.md` and `docs/tools/sub-mcp.md`.

**A simple picture stays simple:** up to about six nodes, one short flow. **A complex one never becomes one long straight row:** put what belongs together into a `subgraph`, let the flow branch or turn, and use the ELK header, which draws the lines with round corners.

**The simplest picture that answers the question is the best:** one line, from left to right or from top to bottom, and equal parts as a grid in one box, as in *Inside the CPLD or FPGA* of `docs/test-framework/test-interfaces.md`.

Boxes get their round corners from `docs/javascripts/mermaid-elk.mjs`: write nothing for them. The width of a box follows its text; for parts of equal rank add `class A,B,C same`, or `wide` for the large boxes, and all have the same size.

**Every picture has colors, and one to three nodes that stand out** with `focus`. It must be readable in the light **and** the dark mode: look at both.

Use the general diagram by default. Use the functional diagram only when the groups matter to the reader.

### Common rules

| Rule | Example |
|---|---|
| Quote every label | `NODE["label"]` |
| Break long labels with `<br/>` | `["Fails at once <br/> and names the holder"]` |
| Emphasize with the `focus` class, not with `**…**` | `class SERVER focus` |
| Do not use `<`, `>`, or `*` patterns inside labels, except `<br/>` | `{execution-id}` instead of `<execution-id>` |
| Color nodes with the shared classes below, not with new colors | `class START entry` |
| Keep the fills transparent and set no text color, so labels stay readable in light and dark mode | `fill:#1c7ed633` |
| Do not add the `mermaid2` plugin; Material renders the diagrams | — |

| Class | Color | Use for | Type |
|---|---|---|---|
| `entry` | Blue | Where the flow starts: AI agent, source file, fault | Both |
| `result` | Green | Intermediate steps and results: lock, firmware, log | Both |
| `focus` | Yellow, thick border | What the page is about: MCP server, virtual board, crash dump | Both |
| `mcp` | Orange, thin border | Sub MCP servers and the parts of the Main MCP; the Main MCP itself is `focus` | Functional |
| `native` | Teal | Linux native tools that a Sub MCP runs: `make`, `perf`, `openocd` | Functional |
| `testing` | Purple | Test side: test interface, test equipment | Functional |
| `target` | Pink | Device under test: embedded target | Functional |

### General diagram

Keep it to one short flow and emphasize one or two nodes with `focus`.

```text
flowchart LR
    START["Start"] --> MIDDLE["Step"] --> END["Result"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class START entry
    class MIDDLE result
    class END focus
```

### Functional diagram

| Rule | Example |
|---|---|
| Start with the ELK header; `docs/javascripts/mermaid-elk.mjs` adds ELK to the site | `layout: elk` |
| Put each functional group in a titled `subgraph` | `subgraph Target["Embedded Target"]` |
| Give each group a dashed border and a lighter fill (`11`) in the color of its nodes; use a thick solid border for the groups that must stand out | `style Target fill:#e6498011,…` |
| Connect a line to the group when it is for all of its nodes, so it does not cross the title | `MCP --> Target` |
| Use `focus` only for the one to three key nodes | `class MCP focus` |
| Label a line only when its meaning is not clear; use a dotted line for a physical connection such as power | `-.->\|power / measure\|` |

```text
---
config:
  layout: elk
  flowchart:
    curve: step
---
flowchart TD
    subgraph Agent["AI Agent"]
        A1["Claude Code"]
        A2["Codex"]
    end

    MCP["MCP Server"]
    LOG["Log"]

    subgraph Target["Embedded Target"]
        T1["SoC"]
        T2["FPGA"]
    end

    A1 & A2 -->|command| MCP
    MCP --> Target
    MCP --> LOG

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    classDef mcp fill:#f08c0033,stroke:#f08c00,stroke-width:2px
    classDef native fill:#0c859933,stroke:#0c8599,stroke-width:2px
    classDef testing fill:#7048e833,stroke:#7048e8,stroke-width:2px
    classDef target fill:#e6498033,stroke:#e64980,stroke-width:2px
    class A1,A2 entry
    class LOG result
    class MCP focus
    class T1,T2 target
    style Agent fill:#1c7ed611,stroke:#1c7ed6,stroke-dasharray:5 5
    style Target fill:#e6498011,stroke:#e64980,stroke-width:3px
```

---

### Long tables

The reader should scroll little. A table with **more than 10 rows shows only the first 6**, and a button **Show all … rows** below it shows the others. `docs/javascripts/long-tables.js` does it for every table by itself, so write the table as usual:

- Put the most important rows first: only these are visible at once.
- A long table of different kinds becomes [tabs](#tabs-instead-of-repeated-headings). Do not put a long table into `???` only because it is long.

---

## Links and structure

**Always link related content to its page of this site**, so that the reader never has to search:

- The first time that a section names a tool, an ID, a command, a setting, or a board with a page of its own, link it there, as close as possible: `[HW_ID](id-structure.md#...)`.
- The box at the top links to the pages before and after, and the box "Next" at the end to the next step. If two pages belong together, each one links to the other.
- Write each thing in one place, and link to it instead of repeating it. Do not link the same word again and again in one section.

| Rule | Example |
|---|---|
| Use relative links to `.md` files | `[Linux Server Setup](../linux-server-setup.md)` |
| Getting Started explains setup; MCP explains use. Link each to the other | `[MCP Overview](tools/overview.md)` |
| Reuse README content by section instead of copying it | `--8<-- "README.md:transport"` |
| Keep the `<!-- --8<-- [start:…] -->` and `[end:…]` markers in `README.md` | `architecture`, `transport`, `roles` |
| List every implemented tool in the overview | `docs/tools/overview.md` |
| Add every new page to `nav` in `mkdocs.yml` | `- Device Locks: tools/device-locks.md` |
| Say for every tool and page whether it belongs to the Main MCP, a Sub MCP, or the Pipeline Runner | `nav` group `MCP`, first column of the tool overview |
| Keep the last `nav` item as the link to the profile page | `Go To My Profile Page` |
| Keep names identical to `.vscode/tasks.json` and workflows | `Mkdocs: Build Strict` |

---

## Required extensions

These `mkdocs.yml` `markdown_extensions` entries support the rules above. Do not remove them.

| Extension | Used for |
|---|---|
| `admonition` | `!!!` boxes |
| `pymdownx.details` | `???` collapsible boxes |
| `pymdownx.superfences` (mermaid fence) | Mermaid diagrams and code inside boxes and tabs |
| `pymdownx.tabbed` (`alternate_style: true`) | `===` content tabs |
| `pymdownx.snippets` (`check_paths: true`) | README sections in several pages, such as `docs/index.md` |
| `pymdownx.emoji` | Icons such as `:fontawesome-brands-github:` |
| `md_in_html` | HTML blocks with Markdown inside |

---

## Check before committing

```bash
python -m mkdocs serve -a 127.0.0.1:8000 # review the pages in the browser
python -m mkdocs build --strict          # fails on broken links and missing pages
python scripts/check_docs.py             # commands, tools, and names agree with the source
```

| Check | How |
|---|---|
| No numbered headings | `grep -rnE "^#+ [0-9]+\. " docs --include=*.md --exclude=SKILL.md` |
| Every page has an abstract | `grep -rLE "^!!! abstract" docs --include=*.md --exclude=SKILL.md` |
| No text-arrow flows left | `grep -rn "        ↓" docs --include=*.md --exclude=SKILL.md` |
