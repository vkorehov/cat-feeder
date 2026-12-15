package com.feeder.setup

import android.os.Handler
import android.os.Looper

/**
 * A Feeder on the cable without a Feeder, for walking the app's USB setup (UX reviews, the bench without a free
 * board; user 2026-12-04 "simulate plug"). Debug builds only: MainActivity's TEST_PLUG / TEST_UNPLUG broadcasts
 * (android/README.md). It answers the setup firmware's lines (firmware/bl616_setup/usb_setup.c, DESIGN.md 3.4a) as a
 * new board on its setup firmware whose check finds the network: ID (from ID_AFTER_MS after the plug, so the app's
 * "reading it" spinner shows as on a real board), PIN OK (any PIN: the server's code is not checked), SSID / PSK OK,
 * COMMIT then STATUS joining -> address -> internet -> saved. The times are rough guesses, not measurements.
 * With [fail] (TEST_PLUG's `--es fail <name>`, a key of [FAILS]) the check stops at that step with the board's failure
 * state (firmware/bl616_common/wifi_check_calc.h), nothing stored, no check-in; a resend with another password then
 * passes (the user put it right), the same password fails again.
 * Nothing reaches a server from here: the check's check-in is logged (tag FeederFake) at the internet step, for a
 * bench script to make it at the mock server, as the real check does.
 */
class FakeBoard(private val id: String, private val fail: String?, private val onLine: (String) -> Unit) {
    companion object {
        const val ID_AFTER_MS = 1500L      // a real board's setup port answers a moment after the USB device is listed
        private val CHECK = listOf(1 to 300L, 2 to 2500L, 3 to 4000L, 4 to 5000L)   // STATUS state at ms after COMMIT
        /** name -> (STATUS states shown before it: joining, address, internet; the failure state; its detail) */
        val FAILS = mapOf(
            "not_found" to Triple(1, 0x10, 0),
            "wrong_password" to Triple(1, 0x11, 15),   // 802.11 reason 15: 4-way handshake timeout
            "no_address" to Triple(2, 0x13, 0),
            "no_internet" to Triple(3, 0x15, 0),
            "no_api" to Triple(3, 0x19, 0))
    }

    private val main = Handler(Looper.getMainLooper())
    private val plugged = android.os.SystemClock.elapsedRealtime()
    private var ssid = ""                  // the network sent (not secret), for the mock check-in line
    private var psk = ""                   // this send's password (hex), only compared, never logged
    private var failedPsk: String? = null  // the password the simulated failure was for

    fun take(l: String) {
        val p = l.split(' ')
        when (p[0]) {
            "ID" -> if (android.os.SystemClock.elapsedRealtime() - plugged >= ID_AFTER_MS)
                say("ID $id 0 3950 1 setup", 50)          // <id> <stored> <mV> <USB power> setup|main
            "SSID" -> {
                ssid = p.getOrNull(1)?.chunked(2)?.map { it.toInt(16).toByte() }?.toByteArray()?.toString(Charsets.UTF_8).orEmpty()
                say("OK", 100)
            }
            "PSK" -> {
                psk = p.getOrNull(1).orEmpty()
                say("OK", 100)
            }
            "PIN", "SETUP", "SERVER" -> say("OK", 100)
            "COMMIT" -> {
                val attempt = p.getOrNull(2) ?: "0"
                val f = FAILS[fail]
                if (f != null && (failedPsk == null || failedPsk == psk)) {
                    failedPsk = psk
                    for ((st, at) in CHECK.take(f.first))
                        say("STATUS $st 0 $attempt", at)
                    say("STATUS ${f.second} ${f.third} $attempt", CHECK[f.first - 1].second + 2000)
                    say("OK", 400)
                    return
                }
                for ((st, at) in CHECK)
                    say("STATUS $st 0 $attempt", at)
                // the real check's API step is the board's check-in (provision.c): at the internet step this line asks
                // the bench's mock board to make it (tools: the watcher on `adb logcat -s FeederFake`); the SSID only,
                // never the password
                main.postDelayed({ android.util.Log.i("FeederFake", "checkin $id ssid=$ssid") }, CHECK[2].second)
                say("OK", 400)                             // the first STATUS comes before the OK, as on the board
            }
            else -> say("ERR CMD", 50)
        }
    }

    fun stop() = main.removeCallbacksAndMessages(null)

    private fun say(l: String, ms: Long) {
        main.postDelayed({ onLine(l) }, ms)
    }
}
