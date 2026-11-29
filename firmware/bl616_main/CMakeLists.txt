cmake_minimum_required(VERSION 3.15)

find_package(bouffalo_sdk REQUIRED HINTS $ENV{BL_SDK_BASE})

# the two-port USB device (usb_console2.c: the shell, the setup lines) replaces the SDK's usb_app/usb_console.c,
# which find_package() added
get_target_property(_app_sources app SOURCES)
list(FILTER _app_sources EXCLUDE REGEX "usb_app/usb_console\\.c$")
set_property(TARGET app PROPERTY SOURCES ${_app_sources})
target_include_directories(app PRIVATE ${BL_SDK_BASE}/bsp/common/usb_app)

# the main firmware placeholder: main.c here, the modules it shares with the setup firmware in firmware/bl616_common.
# This folder first: FreeRTOSConfig.h and lwipopts_user.h are its own
set(S ${CMAKE_CURRENT_SOURCE_DIR}/../bl616_common)
sdk_add_include_directories(${CMAKE_CURRENT_SOURCE_DIR})
sdk_add_include_directories(${S})

# every .hbn_noinit record the setup firmware has (crash_rec, fallback, metrics, wall_clock, evlog): the same HBN RAM addresses
# in both images (bl616_feeder.ld.in sorts them by name)
target_sources(app PRIVATE
               ${CMAKE_CURRENT_SOURCE_DIR}/motor.c
               ${CMAKE_CURRENT_SOURCE_DIR}/presence.c
               ${CMAKE_CURRENT_SOURCE_DIR}/level.c
               ${CMAKE_CURRENT_SOURCE_DIR}/feed.c
               ${CMAKE_CURRENT_SOURCE_DIR}/feedlog.c
               ${CMAKE_CURRENT_SOURCE_DIR}/hbn_sleep.c
               ${CMAKE_CURRENT_SOURCE_DIR}/beep.c
               ${S}/board_pins.c
               ${S}/usb_console2.c
               ${S}/setup_port.c
               ${S}/usb_sense.c
               ${S}/provision_cmd.c
               ${S}/fallback.c
               ${S}/wdg_guard.c
               ${S}/crash_rec.c
               ${S}/metrics.c
               ${S}/tls_link.c
               ${S}/rtc_clock.c
               ${S}/evlog.c
               ${S}/mem_stat.c
               ${S}/device_id.c
               ${S}/wall_clock.c
               ${S}/wifi_sta.c
               ${S}/wifi_check.c
               ${S}/slot.c
               ${S}/api.c)

# crash_rec.c: the trap entry, the Wi-Fi library's stack overflow hook, malloc failures (skill firmware-crash-recorder)
sdk_add_link_options(-Wl,--wrap=exception_entry -Wl,--wrap=vApplicationStackOverflowHook -Wl,--wrap=malloc
                     -Wl,--wrap=calloc -Wl,--wrap=realloc)
sdk_add_compile_definitions(-DWPA_SUPPLICANT_CLEANUP_INTERVAL=1800)
sdk_set_linker_script_macro(${S}/bl616_feeder.ld.in)

# this image's name and the product version (crash_rec.c, api.c; firmware/VERSION)
set(FEEDER_IMAGE main)
include(${S}/feeder_version.cmake)
sdk_set_main_file(main.c)

project(feeder_main)
