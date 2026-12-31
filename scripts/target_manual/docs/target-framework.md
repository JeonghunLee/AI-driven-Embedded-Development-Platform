# Target Framework

!!! abstract "Target Framework"
    How the firmware of {TARGET_NAME} is built up. This page has what rarely changes; an AI agent, such as Codex, writes it from the source.
    [Source Structure](source-structure.md) · [Test Configuration](test-configuration.md)

## Layers

```mermaid
flowchart LR
    APP["Application"] --> OS["OS or RTOS"] --> DRV["Drivers"] --> HW["Hardware"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class APP focus
    class OS,DRV entry
    class HW result
```

!!! info "How to read the picture"
    Each part uses only the part on its right. Remove what your firmware does not have.

## Main Parts

Start order and main tasks or modules, based on the source:

| Task or module | File | What it does |
|---|---|---|
| `{VALUE}` | `{VALUE}` | {VALUE} |

## Pages

Add a page for each topic that your firmware needs, such as Tasks, Drivers, or Protocol, and its line below **Target Framework** in `mkdocs.yml`.

[Next: Source Structure](source-structure.md)
