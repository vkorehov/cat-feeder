# The feeder's BL616 main firmware, slot 0 (image "main"): a placeholder for the feeding firmware (main.c).
#   make          build (in LEAKCAM's K230 build container on an arm64 host: ../bl616_common/host.mk)
#   make publish  this image to the server as bl616_main.bin: the boards fetch it at their next check-in through the
#                 setup firmware (SOFTWARE.md "Check-in and OTA")
#   make push     publish, then the bench board takes it at once (tools/ota_now.py: `presence now` on its console)
#   make usb      publish, then this image straight into slot 0 over USB-C 1 (the fastest on the bench)
#   make clean
FEEDER_ROOT := $(abspath ../..)
HW_ROOT ?= $(abspath $(FEEDER_ROOT)/../k230d-hw)
BL_SDK_BASE ?= $(HW_ROOT)/bouffalo_sdk
SDK_DEMO_PATH ?= $(abspath .)
export BL_SDK_BASE

CHIP ?= bl616
BOARD ?= bl616dk
CROSS_COMPILE ?= riscv64-unknown-elf-

IMAGE_MAX := 0x200000      # slot 0's length (partition_cfg_4M.toml)
# the feeder server on the Raspberry Pi: its image folder (SOFTWARE.md "Server")
PUBLISH_TO ?= pi@192.168.1.159
PUBLISH_DIR ?= feeder-server/images

ifeq ($(FEEDER_IN_CONTAINER),1)
include $(BL_SDK_BASE)/project.build
else
include ../bl616_common/host.mk
endif
