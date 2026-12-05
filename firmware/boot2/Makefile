# The feeder's boot2: the SDK's boot2_isp (examples/boot2_isp, the source of the prebuilt
# boot2_bl616_isp_release_v8.1.8.bin) with one change, patch_boot2.py: it no longer sets IO21/IO22 up as UART0 for its
# UART download. IO21 is the red LED D10 (high = on) and the idle UART line lit it at every boot, so at every HBN wake
# about once a minute (user 2026-12-05: "still led blinking, it might be during resume from hibernate?", "fix"). IO21
# is driven low instead. The feeder never uses boot2's UART download: flashing goes through the ROM over USB
# (tools/bl616_isp.py). Built in the firmware's container (bl616_common/host.mk); the SDK stays untouched (the source
# is copied into build/src).
#   make            -> build/boot2_feeder_bl616.bin
#   make flash      -> writes it at 0x0 over the ROM's USB download (the board on USB: `isp` first, bl616_isp.py)
FEEDER_ROOT := $(abspath ../..)
HW_ROOT ?= $(abspath $(FEEDER_ROOT)/../k230d-hw)
BL_SDK_BASE ?= $(HW_ROOT)/bouffalo_sdk
TOOLCHAIN ?= $(HW_ROOT)/toolchain_gcc_t-head_linux
IMAGE ?= k230-rtos-sdk-build:arm64-x86tc
TOOLS := $(FEEDER_ROOT)/tools
ISP := $(TOOLS)/bl616_isp.py
FLASH_CUBE := $(HOME)/.cache/feeder-flash-cube
FLASHER := $(FLASH_CUBE)/BLFlashCommand-ubuntu
SRC := $(CURDIR)/build/src
OUT := $(CURDIR)/build/boot2_feeder_bl616.bin
ifeq ($(shell uname -m),aarch64)
RUN = docker run --rm --user $$(id -u):$$(id -g) -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
      -v $(HW_ROOT):$(HW_ROOT):ro -v $(FEEDER_ROOT):$(FEEDER_ROOT) -v $(FLASH_CUBE):$(FLASH_CUBE) -w $(SRC)
RUN_IMAGE = $(IMAGE)
else
RUN = env PYTHONDONTWRITEBYTECODE=1
RUN_IMAGE =
endif

.PHONY: all flash clean
all:
	rm -rf $(SRC) && mkdir -p $(SRC)
	cp -a $(BL_SDK_BASE)/examples/boot2_isp/. $(SRC)/
	python3 patch_boot2.py $(SRC)/port/bl616/bflb_port_boot2.c
	$(RUN) -e BL_SDK_BASE=$(BL_SDK_BASE) -e PATH=$(TOOLCHAIN)/bin:/usr/bin:/bin $(RUN_IMAGE) \
	    make -j5 CHIP=bl616 BOARD=bl616dk CROSS_COMPILE=riscv64-unknown-elf- BL_SDK_BASE=$(BL_SDK_BASE)
	cp $(SRC)/build/build_out/boot2_isp_bl616.bin $(OUT)
	@ls -l $(OUT)

FLASH_INI := $(CURDIR)/build/flash_boot2.ini
flash: $(OUT)
	printf '[cfg]\nerase = 1\nskip_mode = 0x0, 0x0\nboot2_isp_mode = 0\n' > $(FLASH_INI)
	printf '\n[boot2]\nfiledir = %s\naddress = 0x0\n' $(OUT) >> $(FLASH_INI)
	port=$$($(ISP)) && \
	$(RUN) --group-add $$(stat -c %g $$port) --device $$port $(RUN_IMAGE) $(FLASHER) --interface=uart \
	    --baudrate=2000000 --port=$$port --chipname=bl616 --config=$(FLASH_INI)
	$(ISP) --boot $$($(ISP))
	@$(ISP) --wait-app

clean:
	rm -rf build
