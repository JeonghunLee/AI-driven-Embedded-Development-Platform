# Licenses

<br/>

!!! abstract "Licenses"
    **This project has the GPL-3.0. The firmware and programs that you build and test with it keep your own license.**
    [System Specification](overview.md) · [Toolchains](../toolchains.md)

## This Project

<br/>

**The license of this server does not apply to what it builds, flashes, and tests:**

| Item | License |
|---|---|
| This server | GPL-3.0-only. Copyright © 2026 Jeonghun Lee. |
| wifisniffer | Apache-2.0. A separate project by the same author. |
| Your own projects in `target_projects` | **Your own license.** The server only builds and tests them, as separate programs. |

<br/>

What the [GPL-3.0](https://github.com/JeonghunLee/AI-driven-Embedded-Development-Platform/blob/main/LICENSE) means for you, if you use this server:

| You can… | What it means |
|---|---|
| Use it inside a company | Without a condition, also with your own changes. You do not have to publish them. |
| Change it | As you like, as long as you do not pass it on. |
| Pass it on | **With the source and your changes, under the same license**, and with the copyright notice. |

## Python Packages

<br/>

All of these packages allow use together with GPL-3.0.

??? note "Package licenses: installed Python packages"
    Check a package on the server with `~/.local/share/lnxdev-mcp/bin/python -m pip show <package>`.

    | License | Packages |
    |---|---|
    | Apache-2.0 | opentelemetry-api, python-multipart |
    | Apache-2.0 OR BSD-2-Clause | packaging |
    | Apache-2.0 OR BSD-3-Clause | cryptography |
    | BSD-2-Clause | Pygments |
    | BSD-3-Clause | click, cocotb, httpcore2, idna, pycparser, setproctitle, sse-starlette, starlette, uvicorn |
    | BSD-3-Clause AND MIT | httpx2 |
    | BSD License | pyserial, pyusb |
    | MIT | annotated-types, anyio, attrs, find_libpython, iniconfig, jsonschema, jsonschema-specifications, pydantic, pydantic_core, PyJWT, pytest, referencing, rpds-py, truststore, typing-inspection |
    | MIT License | h11, mcp, mcp-types, pluggy |
    | MIT-0 | cffi |
    | PSF-2.0 | typing_extensions |

## Tools of the Server

<br/>

These tools run as separate programs and are not part of this repository.

??? note "Tool licenses: Ubuntu packages"
    Find a package’s license at `/usr/share/doc/<package>/copyright`. Where the package data says “see its file,” see its file.

    | Tool | License as Ubuntu names it |
    |---|---|
    | python3-venv | See its file |
    | openssh-client | OpenSSH; Mazieres-BSD-style; public-domain; BSD-3-clause; Powell-BSD-style; Expat-with-advertising-restriction |
    | git | GPL-2; BSD-3-clause; Zlib; LGPL-2.1+; EDL-1.0; GPL-2+ |
    | gh | Expat; BSD-3-Clause |
    | cron | Paul-Vixie's-license; Paul-Vixie's-license and GPL-2+ and ISC; GPL-2+; Artistic; ISC |
    | gcc | See its file |
    | g++ | See its file |
    | cmake | BSD-3-clause; Apache-2.0; Expat; GPL-3+ with Bison exception; Zlib; GPL-2+ with Bison exception |
    | make | GPL-3+ |
    | binutils-arm-none-eabi | See its file |
    | qemu-system-arm | See its file |
    | kicad | See its file |
    | gerbv | GPL-2; GPL-2+; Expat; GPL-3+ |
    | ngspice | BSD-3-clause; BSD-3-clause and CC-BY-SA-4.0 and public-domain; GPL-2+; public-domain; PostgreSQL; LGPL-2 |
    | iverilog | GPL-2+; MIT; BSD-2-clause; LGPL-2+ |
    | gtkwave | See its file |
    | usbutils | See its file |
    | acl | GPL-2+; LGPL-2+ |
    | openocd | GPL-2+; BSD-3-Clause; BSD-3-clause; GFDL-NIV-1.2+; PD; MIT |
    | gdb-multiarch | GPL-3+; LGPL-2.1+; LGPL-2+; GPL-2+; GPL-3+ with GCC-Runtime-3.1 exception; BSD-3-clause |
    | gdb | GPL-3+; LGPL-2.1+; LGPL-2+; GPL-2+; GPL-3+ with GCC-Runtime-3.1 exception; BSD-3-clause |
    | strace | See its file |
    | ltrace | See its file |
    | valgrind | GPL-2.0+; BSD-3-Clause; LGPL-2.1+; other; LGPL-2.0+ |
    | tcpdump | See its file |
    | tshark | GPL-2+; CC0-1.0; public-domain; BSD-2-clause-NetBSD; LGPL-2+; FSL-Kaz |
    | linux-tools-generic | See its file |
    | time | GPL-3+; GPL-2+; freely-redistributable |
    | binutils | See its file |
    | uftrace | GPL-2; GPL-2+; Expat; LGPL-2.1 |
    | procps | LGPL-2.1+; LGPL-2.0+; GPL-2.0+ |
    | sysstat | GPL-2+ |
    | fio | GPL-2; GPL-2+; BSD-2-clause; public-domain; BSD-0-clause |
    | iperf3 | BSD-3-clause-iperf; BSD-2-clause; MIT/X11; BSD-3-clause-iperf+MIT/X11+BSD-3-clause; BSD-3-clause; NCSA |
    | systemd | LGPL-2.1+; CC0-1.0; GPL-2 with Linux-syscall-note exception; Expat; public-domain; GPL-2+ |
    | rt-tests | GPL-2; GPL-2+; LGPL-2.1+ |
    | trace-cmd | GPL-2; LGPL-2.1; LGPL-2.1-or-later; GPL-2.0+ |
    | bpftrace | Apache-2.0; BSD-3-clause; Expat |
    | lttng-tools | LGPL-2.1; GPL-2+; GPL-2; Expat; LGPL-2.1+; GPL-3+ |
    | babeltrace2 | Expat; FSFULLR; GPL-3+; CC-BY-SA-4; FSFAP; GPL-2+ |

## Docker Images

<br/>

An image pushed to Docker Hub passes on all programs in it.

| Image | Made from | What is in it |
|---|---|---|
| `host-build:1.0` | `ubuntu:24.04` | Host build tools |
| `arm-build:1.0` | `ubuntu:24.04` | ARM build tools |
| `esp32-build:6.1.1` | `espressif/idf:v6.1.1` | ESP32 build tools and SDK |

!!! danger "Docker image: passing it on means passing on its programs"
    Keep the copyright files in `/usr/share/doc`. GPL programs need their source to be available. Never put an SDK in an image if its license does not allow it.

## Not Free, or Not to Be Passed On

<br/>

These items belong to their respective companies. Download them there, and do not pass them on.

| Item | Belongs to |
|---|---|
| Designs in `target_reference/`: never in Git | Texas Instruments, Espressif |
| WaveForms and Adept | Digilent |
| Logic 2 | Saleae |
| `nsys` and `ncu` | NVIDIA |
| Models of Ollama | The company of the model, each with its own license |

!!! note "Licenses: this page is no legal advice"
    The texts of the licenses count. These lists were read on the server on 2026-12-31 for version 0.36.0 and can change with an update.

!!! success "Next"
    How this project itself is developed: [Source Structure](../source-structure.md).
