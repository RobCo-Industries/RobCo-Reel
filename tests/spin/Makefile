# A test tape that loops with no call after its first line, for the hang
# test of tests/test_template.py. The top-level Makefile builds it with
# BUILD set, for the QEMU tests only.
PIPOS_SDK ?= ../../external/pip-os/sdk
IMAGE     := SPIN.HTP
KIND      := holotape
SUBTYPE   := utility
NAME      := SPIN
TITLE     := Reel hang test
VERSION   := 0.1.0
SRCS      := main.c
include $(PIPOS_SDK)/pipos-app.mk
