# Build

## Tools

The same tools as Pip-OS, see Pip-OS's [BUILD.md](https://github.com/RobCo-Industries/Pip-OS/blob/98926b10b3b4d8cb0a65ab49a08bf60917b125ef/docs/BUILD.md#tools):

- GNU Make and a POSIX shell.
- `arm-none-eabi-gcc` and binutils, for the tapes and the launcher ROM.
- A host C compiler, `cc`, for the host tests.
- Python 3, standard library only, for the build and the checks.
- For the QEMU tests: `qemu-system-arm`, `qemu-system-aarch64` for `raspi3b`, and mtools. `make test-target` makes a `.venv` and installs pytest and Pillow into it from PyPI, from RobCo-Core's `tests/requirements.txt`.

CI runs everything in the suite's `robco-ci` container, which has all of these.

## Fetch the sources

```sh
git submodule update --init --recursive
```

Pip-OS is the only submodule, in `external/pip-os`. RobCo-Core comes inside it, in `external/pip-os/external/robco-core`. Reel never pins RobCo-Core on its own, so the two cannot drift apart.

## Targets

| Command | What it does |
|---|---|
| `make` | Builds the sample tapes into `build/samples/`. Today that is `build/samples/hello/HELLO.HTP`. |
| `make template` | Fills `templates/holotape-c` into `build/template/holotape-c/` with the project name `HOLOC`, then builds `build/template/holotape-c/build/HOLOC.HTP` there. `make` runs it too. |
| `make CI=1` | The same, with warnings as errors, as CI builds. |
| `make test-host` | The licence check, the workflow check, the tool tests, the pin checks and the host unit tests. |
| `make test-target BOARD=raspi2b` | The QEMU tests on one board. `BOARD=all`, the default, runs the four boards. |
| `make test` | `test-host`, then `test-target`. |
| `make check-licence` | Fails on a GNU licence notice, an SPDX identifier other than MIT, or a C file without an MIT SPDX first line. |
| `make check-workflows` | Runs RobCo-Core's `tools/check_workflow_exprs.py` on `.github/workflows/*.yml` and `*.yaml`. A line with `${{` passes only as `KEY: value`, so every value reaches a script through `env:`, and each `uses:` names a full commit. |
| `make check-pins` | The CI workflow and the doc links name the commits the submodules hold. |
| `make templates-package` | Writes `build/templates-<version>.zip`, the templates package. See [TEMPLATES_PACKAGE.md](TEMPLATES_PACKAGE.md). |
| `make templates-package-check` | Runs Pip-OS's package checker on that archive with its `templates` rules. CI runs it. See [TEMPLATES_PACKAGE.md](TEMPLATES_PACKAGE.md#the-checker). |
| `make clean` | Removes `build/`. |

## How a tape is built

A sample's `Makefile` sets the tape's name and sources, includes `reel/reel.mk`, then the Pip-OS SDK's [`pipos-app.mk`](https://github.com/RobCo-Industries/Pip-OS/blob/98926b10b3b4d8cb0a65ab49a08bf60917b125ef/sdk/pipos-app.mk). `reel.mk` adds Reel's sources to `SRCS` and its headers to the include path. The SDK compiles everything with its own flags: ARMv6, soft float, freestanding. It links with `crt0`, `holotape.ld` and `libpip.a`, seals the image as `ROBCO78` with RobCo-Core's `rimg.py` and verifies it.

```mermaid
flowchart LR
    MAIN["samples/hello/main.c"] --> CC["arm-none-eabi-gcc<br/>SDK flags"]
    REEL["reel/src/*.c"] --> CC
    CC --> LD["link<br/>crt0, holotape.ld, libpip.a"]
    LD --> SEAL["rimg.py seal and verify"]
    SEAL --> HTP["HELLO.HTP"]
```

## How the template is built

A template is copied into a user's project as it stands, so it holds no Makefile. Reel builds it the way a new project would be made:

1. `tools/fill_template.py` copies `templates/holotape-c/` into `build/template/holotape-c/` and replaces `@NAME@` in `template.robco` with `HOLOC`. It writes that file as `HOLOC.robco`, the manifest of the filled project, and every other file under its own path. A path in a template holds no token, so the template names its manifest `template.robco`. It refuses a destination inside the template folder, so nothing is ever written there.
2. Make runs `tests/template/Makefile` in that copy. It sets `NAME`, `TITLE`, `VERSION`, `SUBTYPE`, `ICON`, `ABI` and `SRCS` to the values of the template's manifest, then includes `pipos-app.mk`.

The pinned Pip-OS SDK reads `ABI`: `crt0.S` and every source get the target ABI 1.0, and its headers report ABI 1.0. A program reads the push of the list knob and the knobs, by Pip-OS's [ROM_DEVELOPMENT.md](https://github.com/RobCo-Industries/Pip-OS/blob/98926b10b3b4d8cb0a65ab49a08bf60917b125ef/docs/ROM_DEVELOPMENT.md).

## The hang rule

Pip-OS ends a tape that makes no call into the kernel for `hang_ms`, 10 seconds by default, set by `[watchdog] hang_ms` in `PIPOS.CFG`. The kernel then prints `ev=holo_kill reason=hang`, and `holo_launch` returns `-PIP_ETIMEDOUT`, -42. A tape must make a call at least every `hang_ms`. A wait in `pip_wait_event` counts, also when no event comes, since each poll of the controls counts. A loop that computes for longer must make a call now and then. The spec, RobCo-Core's [PIPOS_ABI.md](https://github.com/RobCo-Industries/RobCo-Core/blob/0d77e864c6ee4581fc6a31488b211a7f2f74db25/docs/spec/PIPOS_ABI.md#hang-recovery), names no special call for this: the entry to any call and the return from it count.

Reel is compiled into the tape from its sources. There is no `libreel.a` yet, because `pipos-app.mk` has no setting for an extra archive.
