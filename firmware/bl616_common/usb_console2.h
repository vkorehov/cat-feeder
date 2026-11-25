/*
 * The feeder's two-port USB device (usb_console2.c): port 0 the BL616 shell and printf (the SDK's usb_console_write()),
 * port 1 the setup lines (setup_port.c).
 */
#ifndef FEEDER_USB_CONSOLE2_H
#define FEEDER_USB_CONSOLE2_H

#include <stddef.h>
#include <sys/types.h>

/* to the host on port 1; dropped while no host is attached or the ring is full */
ssize_t usb_setup_write(const void *data, size_t size);

/* around the setup firmware's PDS sleep: the USB device detached before, attached again after
 * the wake */
void usb_console_suspend(void);
void usb_console_resume(void);

#endif
