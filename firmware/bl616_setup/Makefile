# The feeder's BL616 setup firmware, slot 1 (SOFTWARE.md): BLE provisioning in PDS low power, the check-in, the main
# firmware's download into slot 0, the switch to it.
#   make          build (in LEAKCAM's K230 build container on an arm64 host: ../bl616_common/host.mk)
#   make flash    boot2, both partition-table copies (slot 1 active) and this image into slot 1, then the pairing PIN
#                 and the mTLS identity (firmware/README.md: the first flash of a blank board through PR1)
#   make clean
FEEDER_ROOT := $(abspath ../..)
HW_ROOT ?= $(abspath $(FEEDER_ROOT)/../k230d-hw)
BL_SDK_BASE ?= $(HW_ROOT)/bouffalo_sdk
SDK_DEMO_PATH ?= $(abspath .)
export BL_SDK_BASE

CHIP ?= bl616
BOARD ?= bl616dk
CROSS_COMPILE ?= riscv64-unknown-elf-

IMAGE_MAX := 0x168000      # slot 1's length (partition_cfg_4M.toml)
FLASH_SLOT1 := 1

ifeq ($(FEEDER_IN_CONTAINER),1)
include $(BL_SDK_BASE)/project.build
else
include ../bl616_common/host.mk
endif
