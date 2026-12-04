# Testing

## Host tests

`make test-host` runs, in order:

1. `tools/check_licence.py`: every file is MIT, see [CONTRIBUTING.md](../CONTRIBUTING.md#licence). It does not look inside `external/`.
2. The tests of that script, in `tests/tools/`, with `unittest`.
3. `make check-pins`, then `tests/host/check_pins_test.sh`, which proves that a stale pin in a copy of the repository fails the check.
4. The C tests, `tests/host/test_*.c`, built for the host with RobCo-Core's [`mk/host.mk`](https://github.com/RobCo-Industries/RobCo-Core/blob/86b1ec35d62729a42d3b0797223030a8cd97fc1b/mk/host.mk). They use the CI's flags: `-std=gnu11 -Wall -Wextra -Werror`, with AddressSanitizer and UndefinedBehaviorSanitizer when the compiler has them. When the host compiler is clang, `host.mk` also compiles every file with the cross GCC to catch GCC-only warnings.

Each C test file is one binary that links Reel's sources and RobCo-Core's pure library. Tests use RobCo-Core's `rc_test.h`.

## QEMU tests

`make test-target BOARD=<board>` builds the hello tape, the launcher ROM, the Pip-OS kernel and a card, then runs `tests/test_*.py` with pytest on that board. The boards are `raspi0`, `raspi1ap`, `raspi2b` and `raspi3b`. The harness is RobCo-Core's, loaded through Pip-OS's `pipos_testing` package, see Pip-OS's [TESTING.md](https://github.com/RobCo-Industries/Pip-OS/blob/c799276057eeb831de22efc1e950a1c6ecf6028f/docs/TESTING.md#testing-a-rom-project).

A tape needs a ROM to start it. The test uses its own launcher ROM in `tests/launcher/`. The Makefile builds it once per tape, with `TAPE` set to the tape's file name. It calls `holo_launch(TAPE, "")` once, logs what the call returned and exits. The SDK's `hello` example ROM can launch tapes too, but it waits for a key press, so the test would have to drive its menu.

```mermaid
sequenceDiagram
    participant K as Pip-OS kernel
    participant L as Launcher ROM
    participant T as HELLO.HTP
    K->>L: run PIPBOY/ROM1.ROM
    L->>K: holo_launch HELLO.HTP
    K->>T: run in the holotape slot
    T-->>K: log "hello: reel 0.1.0", exit 0
    K-->>L: 0
    L-->>K: log "launcher: HELLO.HTP returned 0", exit 0
    K-->>K: ev=ready
```

`tests/test_hello.py` waits for `ev=ready`, then checks the tape's line against the version in `reel/include/reel/reel.h`, the launcher's line, the ROM's exit status and that no exception marker was printed.

### The template test

`tests/test_template.py` boots the tape that `make template` built. It writes its own card in the test's temporary folder: `/PIPBOY/PIPOS.CFG` with the text of the spec's simulator card, the launcher built with `TAPE=HOLOC.HTP`, and the tape in `/PIPBOY/HOLO/`. The card has no `PIPOS.IMG` and no `config.txt`, since QEMU reads neither. Then it:

1. Waits for the tape's line `tape: ready`.
2. Compares a capture of the screen with `templates/holotape-c/tests/golden/start/ready.png`, pixel for pixel. Every board compares with the same image.
3. Pushes the list knob with the script key `dial_push` and waits for `ev=ready`.
4. Checks that the launcher logged exit status 0 and that no exception marker was printed.

### The hang tests

Two more tests in `tests/test_template.py` check the kernel's hang rule. Their card holds the simulator text plus `[watchdog]` with `hang_ms = 5000`, the smallest value the kernel allows. The simulator text itself stays as the spec gives it.

- `test_template_wait_is_not_a_hang` waits for `tape: ready`, then sends `wait 12000` on the script channel, which answers after 12 seconds of guest time. It checks that no `ev=holo_kill`, no `ev=hang` and no second `ev=boot` came, and that the launcher logged no return. Then a push of the list knob ends the tape with status 0.
- `test_spin_tape_is_ended_for_a_hang` runs the tape of `tests/spin`, which logs `tape: spinning` and loops with no call. The kernel ends it with `ev=holo_kill reason=hang`, and the launcher logs `returned -42`. It proves the rule is on in the test card, so the first test cannot pass because the rule is off.

The Makefile builds the spin tape and a launcher for it with the other launchers.

To write the golden image again, run the test once on one board with `REEL_UPDATE_GOLDEN=1`, look at the image, then run all four boards without it.

QEMU and the tests run on Linux and macOS. They are not checked on real hardware.
