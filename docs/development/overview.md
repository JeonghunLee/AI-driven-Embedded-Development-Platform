# Development Overview

<br/>

!!! abstract "Development"
    For everybody who **develops firmware or this server**: how to look into a board, what works today, and what comes next.

```mermaid
flowchart LR
    D["Your firmware <br/> does not work"] --> S["Serial, GDB, <br/> Crash Analysis"] --> F["Find the cause, <br/> and fix it"]
    Q["Can the server <br/> do this?"] --> I["Implementation <br/> Status"]
    I -->|not yet| R["Pipeline Plan, <br/> Development Roadmap"]

    classDef entry fill:#1c7ed633,stroke:#1c7ed6,stroke-width:2px
    classDef result fill:#2f9e4433,stroke:#2f9e44,stroke-width:2px
    classDef focus fill:#f08c0033,stroke:#f08c00,stroke-width:4px,font-weight:bold
    class D,Q entry
    class S,I focus
    class F,R result
```

The picture starts with your question, and the orange box is the page that answers it.

| Page | What you find there |
|---|---|
| **[Serial, GDB, and Crash Analysis](serial-gdb-crash.md)** | Read the UART, stop the processor, and find the line of the source that crashed |
| **[Implementation Status](implementation-status.md)** | What works today, and whether it was tried with real hardware |
| [Pipeline Plan](../pipeline-plan.md) | How the pipelines are designed, and why |
| [Development Roadmap](development-roadmap.md) | What comes next |

!!! success "Next"
    Look into a board with [Serial, GDB, and Crash Analysis](serial-gdb-crash.md).
