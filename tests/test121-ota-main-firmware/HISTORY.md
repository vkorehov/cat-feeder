# test121-ota-main-firmware: history

Earlier runs, superseded findings and obstacles, newest first. Current state: README.md.

Copied on 2026-11-25 from LEAKCAM tests/test130-ota-upgrade (k230d-hw); its LEAKCAM runs are not carried over (they were on the LEAKCAM board).

## Runs

### Automated run 2026-11-27 (run.py, 184 s): pass

10/10 checks pass.

2026-11-27 21:11: 10 of 10. The boot-guard step now triggers the guard's action from the console (`switch_to_setup
guard`, added to the main firmware): two ways of making "starts without a check-in" on the bench (waiting for each
start's failed check-in; resetting as soon as the shell answers) both ended in "the server lost" after three failed
contacts, because the board has joined Wi-Fi and tried the server before its console is back. The guard's counting
of starts is therefore not shown on the board. An earlier run that evening failed in a cascade from my own edit,
which had duplicated a section of run.py; repaired.


### Automated run 2026-11-27 (run.py, 187 s): **FAIL**

9/10 checks pass. Failed: boot guard: three starts without a check-in, the fourth -> the setup firmware, slot 0 kept out (setup after 3 resets; ota: main 0.1+gc049ebf-dirty-202611271705, sha f817cdc75968f726..., ok (the switch allowed)).


### Automated run 2026-11-27 (run.py, 392 s): **FAIL**

9/14 checks pass. Failed: ... slot 0 not switched to (ota: broken or none) (ota: main 0.1+gc049ebf-dirty-202611271705, sha f817cdc75968f726..., ok (the switch allowed)); ... the evlog says failed (['begins', 'checked']); download cut (the server stopped mid-way): refused, the setup firmware stays (no download line); after the refusals: the next check-in: offered, downloaded into slot 0, checked, running 0.1+gc049ebf-dirty-202611271705 (101 s from the check-in; ('setup', '0.1+gc049ebf-dirty-202611271742'); evlog []); boot guard: three starts without a check-in, the fourth -> the setup firmware, slot 0 kept out (setup after 0 resets; ota: main 0.1+gc049ebf-dirty-202611271705, sha f817cdc75968f726..., broken (no switch)).


### Automated run 2026-11-27 (run.py, 273 s): **FAIL**

8/10 checks pass. Failed: boot guard: three starts without a check-in -> the setup firmware, slot 0 kept out (setup after 2 starts; ota: main 0.1+gc049ebf-dirty-202611271525, sha 32e1285098e4a579..., ok (the switch allowed)); boot guard: the same version is not offered again, the setup firmware stays (m[31mswitch_to_main: command not found.
[0m[36mbouffalolab />[0m[0m
[0m[36mbouffalolab />[0m).

2026-11-27 evening, read from the code, not yet shown on the board: the boot-guard step no longer reaches the guard.
With the server down every start ends in a failed contact, and the count of failed contacts survives a `reboot`
(`missed n of 3`): the third one sends the main firmware to setup as `lost` (MISSED_MAX 3) before the guard's fourth
start (GUARD_STARTS 3 before this one). `lost` does not keep the version out of slot 0, so the setup firmware went
back to it ("ok (the switch allowed)") and the two guard checks failed. The OTA itself passed 8 of 8 (offer,
download, SHA check, refusals, the next version). Open: the step must make starts that end before a contact is
counted (a reset within the first seconds), then be rerun.


### Automated run 2026-11-27 (run.py, 0 s): **FAIL**

not run: no second main firmware image (--other).


## Obstacles

- two tagged main firmware builds with different versions are needed: the build in firmware/bl616_main and --other <bin> (2026-11-27, automated run)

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
