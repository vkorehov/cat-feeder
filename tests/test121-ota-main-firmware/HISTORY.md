# test121-ota-main-firmware: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test130-ota-upgrade (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

## Obstacles

- 2026-11-25, board 7C3E8262BA4F (V1): **the board was taken to hold no Wi-Fi network; it did.** It checked in and was offered the image at
  20:41:07 UTC, before the cable setup ran. The state had been carried over from memory, not read with `provision`.
- 2026-11-25, board 7C3E8262BA4F (V1): the server was not deployed until the user said so (an outward step, asked first); `deploy.sh` then ran clean
  (no fcm.json: failed feedings only logged).
- 2026-11-25 ~20:45 UTC, board 7C3E8262BA4F (V1), the first OTA on a real board (server deployed to the Pi the same hour,
  Wi-Fi given over the cable with tools/usb_setup.py: STATUS 1-4, OK). **The download stopped after 3868 B in 1.7 s**,
  twice (`evlog`: "download failed, 3868 B"; the console: `ota: download state 0x03 detail 0, 3868 of 1186096 B`), the
  TLS session fine. Cause: Go grows its TLS records (1x, 2x, 3x, 4x the MSS payload, then 16 KB); the fourth, ~4764 B,
  is over the board's 4096 B mbedTLS buffer (defconfig CONFIG_MBEDTLS_SSL_MAX_CONTENT_LEN), `mbedtls_ssl_read` fails
  and wifi_check.c took that as the end of the answer. Fix on the server: the image is written and flushed in pieces of
  2048 B (`RecordMax`, `SmallWrites`, main.go; test `TestOTARecordsFitTheBoard` reads the records' lengths off the
  wire: 16401 B without the fix). After it: `ota: 1186096 B in 15149 ms, SHA-256 read back in 169 ms` (78 KB/s), the
  switch to main by itself, `led` answers there. Open: wifi_check.c does not tell a read error from the end of the
  answer (the length check caught it here).
