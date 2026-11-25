/*
 * The setup lines on the USB device's port 1 (usb_console2.c; DESIGN.md 3.4a; the BL616's own USB is the phone's device). One line per command, ended by CR or LF; commands and answer
 * keywords uppercase, values hex or decimal. Both firmwares answer these two here:
 *
 *   ID                       -> ID <device id> <network stored 0|1> <battery mV, -1 none> <USB power 0|1> setup|main
 *   PIN <6 digits>           -> OK | ERR PIN | ERR LOCKED   (the board's pairing PIN, the same as BLE's, from the server;
 *                                                            5 wrong = locked until the next USB session)
 *   anything else before PIN -> ERR AUTH
 *
 * and hand every other line, after PIN, to the firmware's setup_port_line() (the setup firmware: usb_setup.c; the main
 * firmware: SETUP in main.c). A session is one USB configuration: a new host (a plug) starts without PIN. The lines
 * carry the credentials: nothing here prints a line, and none ever goes to port 0.
 */
#ifndef FEEDER_SETUP_PORT_H
#define FEEDER_SETUP_PORT_H

#include <stdbool.h>
#include <stdint.h>

/* from the USB console task: bytes the host wrote to port 1 */
void setup_port_rx(const uint8_t *data, uint32_t len);
/* a new USB session: no PIN, no wrong tries, no half line */
void setup_port_reset(void);
/* one answer line to the host (CR LF added) */
void setup_port_answer(const char *line);
/* the PIN was given in this session */
bool setup_port_authed(void);
/* the stored pairing PIN (easyflash "pair_pin", `provision pin`), 0..999999; -1 when none */
int setup_port_pin(void);

/* given by each firmware: a line after PIN, its command (uppercase word) and the rest; answers with
 * setup_port_answer() (ERR CMD for an unknown one). Runs in the USB console task: it must not block */
void setup_port_line(const char *cmd, char *arg);

#endif
