# SPDX-License-Identifier: MIT
"""The holotape-c template in QEMU.

`make template` fills templates/holotape-c into build/template/ with
tools/fill_template.py and builds it through tests/template/Makefile.
This test writes a card with the PIPOS.CFG of the spec's simulator card
(STUDIO_CLI.md, "The simulator card"), the template launcher ROM and the
tape. It waits for the tape's line, compares the screen with the
template's golden image, pushes the list knob with dial_push and reads the exit status that
the launcher logs.

Two tests check the kernel's hang rule with `[watchdog] hang_ms = 5000`,
the smallest value the kernel allows. The template waits 12 seconds of
guest time with no input and is not ended. The spin tape of tests/spin
loops with no call and is ended, which proves the rule is on in the card.

Set REEL_UPDATE_GOLDEN=1 to write the golden image from the capture, then
look at it before committing it.
"""

import os
import re

import pytest
from conftest import ROOT, _built
from pipos_testing import TIMEOUT, booted, check_golden, make_card, no_exception, press, screenshot

GOLDEN = os.path.join(ROOT, "templates", "holotape-c", "tests", "golden", "start", "ready.png")
READY_LINE = re.compile(r"^tape: ready\r?\n", re.M)

HANG_MS = 5000
IDLE_MS = 12000
ETIMEDOUT = 42  # PIP_ETIMEDOUT in the SDK's pipos/abi.h

# The simulator card's /PIPBOY/PIPOS.CFG, byte for byte: 11 lines, 113 bytes.
SIM_CFG = (b"[display]\nscheme = green\nline_delay_ms = 0\nbackend = hdmi\n\n"
           b"[audio]\nvolume = 100\nbeep = no\n\n[holotape]\nslot = off\n")


# The simulator card's text with the hang rule at its smallest limit.
HANG_CFG = SIM_CFG + f"\n[watchdog]\nhang_ms = {HANG_MS}\n".encode()


def write_card(path, cfg, rom, name, tape):
    files = {"PIPBOY/PIPOS.CFG": cfg}
    for card_path, src in (("PIPBOY/ROM1.ROM", rom), (f"PIPBOY/HOLO/{name}.HTP", tape)):
        with open(src, "rb") as f:
            files[card_path] = f.read()
    return make_card(path, files)


def template_files(request):
    name = request.config.getoption("--template-name")
    tape = _built(request, "template", "holotape-c", "build", f"{name}.HTP")
    rom = _built(request, "launcher-template", "ROM1.ROM")
    return name, rom, tape


@pytest.fixture
def template_card(request, tmp_path):
    name, rom, tape = template_files(request)
    return name, write_card(tmp_path / "sd.img", SIM_CFG, rom, name, tape)


def returned_line(name):
    return re.compile(rf"^launcher: {name}\.HTP returned (-?\d+)\r?\n", re.M)


def markers(vm, ev):
    return [m for m in vm.markers() if m.get("ev") == ev]


def test_sim_cfg_is_the_spec_text():
    assert len(SIM_CFG) == 113 and SIM_CFG.count(b"\n") == 11


def test_template_screen_and_exit(kernel_image, template_card, board, tmp_path):
    name, card = template_card
    returned = returned_line(name)
    # The tape waits for a push, so the kernel prints ev=ready only after it.
    with booted(kernel_image, board, sd=card, wait="jump") as vm:
        vm.wait_for(READY_LINE, timeout=TIMEOUT)
        check_golden(screenshot(vm, tmp_path), GOLDEN, update_var="REEL_UPDATE_GOLDEN")
        assert not returned.findall(vm.serial), vm.serial
        press(vm, "dial_push")
        vm.wait_for(re.compile(r"@RC stage=pipos ev=ready rom=\d\n"), timeout=TIMEOUT)
        assert len(READY_LINE.findall(vm.serial)) == 1, vm.serial
        assert returned.findall(vm.serial) == ["0"], vm.serial
        exits = [m for m in vm.markers() if m.get("ev") == "rom_exit"]
        assert [m.get("status") for m in exits] == ["0"], vm.serial
        no_exception(vm)


def test_template_wait_is_not_a_hang(request, kernel_image, board, tmp_path):
    name, rom, tape = template_files(request)
    card = write_card(tmp_path / "sd.img", HANG_CFG, rom, name, tape)
    returned = returned_line(name)
    with booted(kernel_image, board, sd=card, wait="jump") as vm:
        vm.wait_for(READY_LINE, timeout=TIMEOUT)
        # The script channel's wait answers after IDLE_MS of guest time.
        assert vm.script(f"wait {IDLE_MS}", timeout=TIMEOUT + IDLE_MS / 1000).status == "ok"
        assert not markers(vm, "holo_kill"), vm.serial
        assert not markers(vm, "hang"), vm.serial
        assert vm.serial.count("ev=boot ") == 1, vm.serial
        assert not returned.findall(vm.serial), vm.serial
        press(vm, "dial_push")
        vm.wait_for(re.compile(r"@RC stage=pipos ev=ready rom=\d\n"), timeout=TIMEOUT)
        assert returned.findall(vm.serial) == ["0"], vm.serial
        assert [m.get("status") for m in markers(vm, "rom_exit")] == ["0"], vm.serial
        assert markers(vm, "config")[0].get("hang_ms") == str(HANG_MS), vm.serial
        no_exception(vm)


def test_spin_tape_is_ended_for_a_hang(request, kernel_image, board, tmp_path):
    tape = _built(request, "spin", "SPIN.HTP")
    rom = _built(request, "launcher-spin", "ROM1.ROM")
    card = write_card(tmp_path / "sd.img", HANG_CFG, rom, "SPIN", tape)
    with booted(kernel_image, board, sd=card, wait="jump") as vm:
        vm.wait_for(re.compile(r"^tape: spinning\r?\n", re.M), timeout=TIMEOUT)
        vm.wait_for(returned_line("SPIN"), timeout=TIMEOUT + 2 * HANG_MS / 1000)
        assert [m.get("reason") for m in markers(vm, "holo_kill")] == ["hang"], vm.serial
        assert returned_line("SPIN").findall(vm.serial) == [str(-ETIMEDOUT)], vm.serial
        assert not markers(vm, "hang"), vm.serial
        assert vm.serial.count("ev=boot ") == 1, vm.serial
