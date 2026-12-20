# The build, flash and publish of the feeder's two BL616 firmwares (firmware/bl616_setup, firmware/bl616_main). Their
# Makefiles set FEEDER_ROOT (this repository), HW_ROOT (the k230d-hw directory: LEAKCAM's bouffalo_sdk and T-Head
# toolchain) and BL_SDK_BASE first. The feeder never writes into HW_ROOT: the container mounts it read-only.
#
# The T-Head RISC-V toolchain is x86-64 only. On an arm64 host the build runs in LEAKCAM's K230 build container
# (k230d-hw LEAKCAM/firmware/BUILD.md 2.2: native arm64 Debian with amd64 runtime libraries), which this file starts by
# itself; on an x86-64 host it runs directly. Flashing likewise, with the x86-64 BLFlashCommand-ubuntu (the SDK's
# BLFlashCommand-arm is a 32-bit armhf binary and does not start on an arm64-only host).
#
# The SDK must carry LEAKCAM's sdk_patch.py changes (LE Secure Connections, no keys on the console, the PSA options):
# sdk_check.py stops the build if one is missing; LEAKCAM's own build applies them.
TOOLCHAIN ?= $(HW_ROOT)/toolchain_gcc_t-head_linux
IMAGE ?= k230-rtos-sdk-build:arm64-x86tc
TOOLS := $(FEEDER_ROOT)/tools
ISP := $(TOOLS)/bl616_isp.py
# the SDK's flasher writes its logs and its image-creation files into its own folder (log/, chips/bl616/): it runs
# from a private copy, made once, so HW_ROOT stays untouched
FLASH_CUBE := $(HOME)/.cache/feeder-flash-cube
FLASHER := $(FLASH_CUBE)/BLFlashCommand-ubuntu
ifeq ($(shell uname -m),aarch64)
RUN = docker run --rm --user $$(id -u):$$(id -g) -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
      -v $(HW_ROOT):$(HW_ROOT):ro -v $(FEEDER_ROOT):$(FEEDER_ROOT) -v $(FLASH_CUBE):$(FLASH_CUBE) -w $(CURDIR)
RUN_IMAGE = $(IMAGE)
else
RUN = env PYTHONDONTWRITEBYTECODE=1
RUN_IMAGE =
endif

.DEFAULT_GOAL := all
$(FLASHER):
	mkdir -p $(FLASH_CUBE)
	tar -C $(BL_SDK_BASE)/tools/bflb_tools/bouffalo_flash_cube --exclude='*.exe' --exclude='*-macos' \
	    --exclude='*-freebsd' --exclude='*-arm' --exclude=BLFlashCube-ubuntu --exclude='./log/*' -cf - . | \
	    tar -C $(FLASH_CUBE) -xf -
.PHONY: all build flash publish push usb usb-slot0 clean
# The SDK's own build (project.build) deletes the CMake cache and regenerates autoconfig.h on every make, so every
# build recompiled the whole SDK: over 10 min. With the configuration unchanged (defconfig and
# CMakeLists.txt older than the cache) the generated build in build/ runs directly: only changed files compile, and
# CMake still re-runs by itself when one of its files changed. Otherwise the SDK's path.
# The ELF goes first: post_build appends the DWARF CFI table (bflb_flash.cmake, CONFIG_BACKTRACE) to the .bin, and on
# a make that relinked nothing it appended it a second time to the old .bin (+20480 B on every other build, 2026-12-16)
INCREMENTAL := $(foreach f,defconfig CMakeLists.txt,[ build/CMakeCache.txt -nt $(f) ] &&) true
all build:
	mkdir -p $(FLASH_CUBE)
	python3 $(FEEDER_ROOT)/firmware/bl616_common/sdk_check.py $(BL_SDK_BASE)
	$(RUN) -e FEEDER_IN_CONTAINER=1 -e BL_SDK_BASE=$(BL_SDK_BASE) -e PATH=$(TOOLCHAIN)/bin:/usr/bin:/bin $(RUN_IMAGE) \
	    sh -c 'if $(INCREMENTAL); then rm -f build/build_out/*_bl616.elf; for t in pre_build all post_build combine; do \
	        make --no-print-directory -C build -j8 $$t || exit 1; done; else make -j5; fi'
	@ls -l build/build_out/*_bl616.bin
	@python3 $(TOOLS)/image_check.py $(IMAGE_MAX) build/build_out/*_bl616.bin

# Each image carries "feeder-build <image> <version>" (crash_rec.c, SOFTWARE.md "Names"); every flashed or published ELF
# is kept as ~/.cache/feeder-elf/<image>-<version>.elf: the crash record names its build, and crash_decode.py finds the
# ELF by it. No commas inside $(if ...) recipes: make splits on them.
ELF_KEEP := $(HOME)/.cache/feeder-elf
ELF := $(firstword $(wildcard build/build_out/*_bl616.elf))
BIN := $(ELF:.elf=.bin)
build_tag = $$(grep -ao 'feeder-build [a-z_]* [0-9A-Za-z.+-]*' $(1) | head -1)
keep_elf = t="$(call build_tag,$(1:.elf=.bin))"; [ -n "$$t" ] || { echo "no feeder-build tag in $(1:.elf=.bin)"; exit 1; }; \
	set -- $$t; mkdir -p $(ELF_KEEP); cp $(1) "$(ELF_KEEP)/$$2-$$3.elf"; echo "$$t"

ifdef FLASH_SLOT1
# `make flash` (bl616_setup only, SOFTWARE.md "Flash layout"): boot2 at 0 (firmware/boot2: the SDK's with IO21 kept low), the partition table into both of boot2's
# copies (0xE000, 0xF000) with the FW entry's active index 1, and this image into slot 1 (0x210000). Slot 0 is not
# touched: it holds the main firmware once the setup firmware downloaded one (ota.c). A blank board so starts the setup
# firmware; a board with a main firmware starts it too, checks in and switches to the main firmware by itself
# (switch_to_main.c), so slot 1 active is right in both cases and nothing on the board has to be asked first. Both
# copies, because after a slot switch (slot.c) the copy at 0xF000 can be the newer one and would win otherwise.
# Then the pairing PIN and the mTLS identity, each stored once (tools/provision_pin.py, tools/provision_tls.py).
FLASH_INI := $(CURDIR)/build/flash_feeder.ini
flash: $(FLASHER)
	@$(call keep_elf,$(ELF))
	python3 $(TOOLS)/image_check.py $(IMAGE_MAX) $(BIN)
	python3 $(TOOLS)/partition_slot1.py build/build_out/partition.bin build/partition_slot1.bin
	printf '[cfg]\nerase = 1\nskip_mode = 0x0, 0x0\nboot2_isp_mode = 0\n' > $(FLASH_INI)
	$(MAKE) -C $(FEEDER_ROOT)/firmware/boot2       # the feeder's boot2 (no UART on the LED pin), not the SDK's
	printf '\n[boot2]\nfiledir = %s\naddress = 0x0\n' $(FEEDER_ROOT)/firmware/boot2/build/boot2_feeder_bl616.bin >> $(FLASH_INI)
	printf '\n[partition]\nfiledir = %s\naddress = 0xE000\n' $(CURDIR)/build/partition_slot1.bin >> $(FLASH_INI)
	printf '\n[partition1]\nfiledir = %s\naddress = 0xF000\n' $(CURDIR)/build/partition_slot1.bin >> $(FLASH_INI)
	printf '\n[FW1]\nfiledir = %s\naddress = 0x210000\n' $(abspath $(BIN)) >> $(FLASH_INI)
	port=$$($(ISP)) && \
	$(RUN) --group-add $$(stat -c %g $$port) --device $$port $(RUN_IMAGE) $(FLASHER) --interface=uart \
	    --baudrate=2000000 --port=$$port --chipname=bl616 --config=$(FLASH_INI)
	$(ISP) --boot $$($(ISP))
	@$(ISP) --wait-app
	@python3 $(TOOLS)/provision_pin.py
	@python3 $(TOOLS)/provision_tls.py
endif

ifdef PUBLISH_TO
# `make publish` (bl616_main only, SOFTWARE.md "Check-in and OTA"): the built image into the server's image folder as
# bl616_main.bin, under a temporary name first and then renamed, so the server never reads a half-copied file; the
# server rereads it when its time stamp changes and offers it at the boards' next check-in. Builds first (only changed
# files compile): `make usb` on 2026-11-26 wrote the day-old image after a source change, with exit 0.
publish: build
	@$(call keep_elf,$(ELF))
	python3 $(TOOLS)/image_check.py $(IMAGE_MAX) $(BIN)
	scp -q $(BIN) $(PUBLISH_TO):$(PUBLISH_DIR)/bl616_main.bin.tmp
	ssh $(PUBLISH_TO) 'mv -f $(PUBLISH_DIR)/bl616_main.bin.tmp $(PUBLISH_DIR)/bl616_main.bin'
	@echo "published to $(PUBLISH_TO):$(PUBLISH_DIR)/bl616_main.bin"

# `make push`: publish, then the board on the bench takes it now over its console instead of at its next check-in
push: publish
	python3 $(TOOLS)/ota_now.py $(BIN)

# `make usb`: the fast way on the bench (user, 2026-11-25): publish (the server then offers nothing else), this image
# written straight into slot 0 (0x10000) over USB-C 1 with the board in its main firmware, then the OTA's flash keys
# set to match (tools/main_keys.py). Only slot 0 is written: boot2, the partition table and the stored keys stay.
USB_INI := $(CURDIR)/build/flash_main_usb.ini
usb: publish usb-slot0
# `make usb-slot0`: the same write without publishing, for a bench board on the server's no-offer list
# (server/longpoll.go offers(): it keeps the build flashed here, and no other board is offered it)
usb-slot0: build $(FLASHER)
	printf '[cfg]\nerase = 1\nskip_mode = 0x0, 0x0\nboot2_isp_mode = 0\n' > $(USB_INI)
	printf '\n[FW0]\nfiledir = %s\naddress = 0x10000\n' $(abspath $(BIN)) >> $(USB_INI)
	port=$$($(ISP)) && \
	$(RUN) --group-add $$(stat -c %g $$port) --device $$port $(RUN_IMAGE) $(FLASHER) --interface=uart \
	    --baudrate=2000000 --port=$$port --chipname=bl616 --config=$(USB_INI)
	$(ISP) --boot $$($(ISP))
	@$(ISP) --wait-app
	python3 $(TOOLS)/main_keys.py $(BIN)
endif

clean:
	rm -rf build
