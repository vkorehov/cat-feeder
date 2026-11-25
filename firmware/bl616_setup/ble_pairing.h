/*
 * BLE, used for one thing only: setting the Wi-Fi credentials (and checking them before they are stored). The
 * UUID base the feeder's (SOFTWARE.md "BLE").
 *
 * The device advertises as its device ID (device_id.h) and exposes one provisioning service. Its characteristics
 * need an authenticated link: LE Secure Connections passkey entry with a per-device PIN, stored on the board at flash
 * time (easyflash "pair_pin", `provision pin`, tools/provision_pin.py); only the server knows how it is derived and
 * gives it to the app (GET /v1/devices/<id>/pin) right before it pairs. No PIN stored: no advertising. Just Works is
 * refused; no USB power gate (the PIN proves the phone).
 *
 *   service  4644a000-4645-4544-4552-000000000001
 *   SSID     ...0002  write, authen.      Wi-Fi SSID (UTF-8, <= 32 bytes)
 *   PSK      ...0003  write, authen.      Wi-Fi passphrase (8..63 bytes)
 *   COMMIT   ...0004  write, authen.      1 byte: 0x01 check, then store if the check passed;
 *                                          0x02 store without checking (set up away from the router);
 *                                          + 4 bytes: the phone's attempt id (little-endian 32 bit)
 *   STATUS   ...0005  read, notify,        7 bytes: state, detail (LE16), attempt id (LE32): the last
 *                     authenticated        commit's state, kept across connections. States in
 *                                          wifi_check_calc.h: progress (joining, address, internet), then
 *                                          saved or the failure. STATUS is the state: a notification or
 *                                          the link can be lost, so the phone also reads it and, after a
 *                                          lost link, reconnects and reads it for its attempt id
 *
 * The check (wifi_check.h) joins the network, gets an address by DHCP, fetches a well-known URL and checks in at the
 * server, from the BL616 itself, so a wrong password, a network out of reach, a network without internet and one
 * without the server are all told apart before anything is stored.
 */
#ifndef FEEDER_BLE_PAIRING_H
#define FEEDER_BLE_PAIRING_H

#include <stdbool.h>

/* Initialise the BLE controller and host and register the service (RF must be up); advertising follows
 * ble_pairing_advertise(). Must run inside a FreeRTOS task (the host calls back from its own tasks). */
void ble_pairing_start(void);
/* advertise or not; a held connection stays, advertising resumes after it as wanted */
void ble_pairing_advertise(bool on);
/* the advertising interval in ms (20 .. 10240): 2 s asleep, 100 ms awake (setup_boot.h) */
void ble_pairing_adv_interval(unsigned int ms);
/* the stored pairing PIN, 0..999999; -1 when none (`provision pin` stores it) */
int ble_pairing_pin(void);
/* the board has USB power (the advertisement's flags byte, bit 1): setup_sleep.c */
bool ble_pairing_usb_power(void);
/* a phone is connected (switch_to_main.c waits for it to leave) */
bool ble_pairing_connected(void);
/* the low-power sleep path is safe for BLE now: the host advertising, never before BLE runs unless it never will (the
 * setup firmware's idle hook) */
bool ble_pairing_sleep_ok(void);
/* BLE will not start in this boot (no pairing PIN): the sleep is safe without it (setup_boot.c) */
void ble_pairing_never(void);
/* cb(true) when a phone connects, cb(false) when it has left and advertising was restarted (setup_sleep.c: awake for
 * a session, the sleep back 1 s later) */
void ble_pairing_link_cb(void (*cb)(bool up));
/* given by main.c: called after new credentials are stored, from the BLE host or the check's task (must not block):
 * a check-in follows once the phone left (switch_to_main.c) */
void ble_credentials_stored(void);

#endif
