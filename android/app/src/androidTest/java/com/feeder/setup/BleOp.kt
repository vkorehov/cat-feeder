package com.feeder.setup

import android.annotation.SuppressLint
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothManager
import android.bluetooth.BluetoothProfile
import android.bluetooth.BluetoothStatusCodes
import android.bluetooth.le.ScanCallback
import android.bluetooth.le.ScanFilter
import android.bluetooth.le.ScanResult
import android.bluetooth.le.ScanSettings
import android.content.Context
import android.os.Build
import android.os.Bundle
import android.os.ParcelUuid
import android.os.SystemClock
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import androidx.test.uiautomator.By
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.regex.Pattern

/**
 * The test driver: one BLE operation per call against a Feeder board, the result as JSON in the instrumentation status
 * `result`. A test script chains the calls and checks the board's console between them (tests/test102 drives
 * it; test040 and the references below dated before 2026-11-25 are runs on an earlier board):
 *
 *   adb shell am instrument -w -r -e op <op> [-e key value ...] com.feeder.setup.test/androidx.test.runner.AndroidJUnitRunner
 *
 *   op scan     secs: first advertisement with the service UUID: name (the serial), address, rssi, ms
 *   op unpair   address: the phone's bond removed
 *   op session  address, pair (accept | cancel | skip), pin (the board's 6 digits, from the server; without it a PIN
 *               dialog is cancelled: a phone without the app), mtu (247; 23 = no exchange: long values go as offset writes),
 *               writes: "char:hex,char:hex,..." (char ssid | psk | commit), each write's GATT status; then the STATUS
 *               notifications until a final state or secs; drop_at: disconnect on that state (hex, e.g. 01)
 *   op app      the setup app itself, as a user meets it (test102): opens it, waits for the board found and picked,
 *               the network (ssid, psk: hex; empty = open), Pair, check and save, the pairing dialogs accepted; every help text with its time (the app
 *               shows the SSID, never the passphrase) until the buttons are back or secs; anyway=1: then Save
 *               without checking, where the app offers it. On the status screen (Feeders remembered) it opens the
 *               setup screen first (the three-lines menu, Setup). The board on the USB cable is picked first (USB >
 *               BLE, tests/test104); hold: secs the screen is watched after the send
 *   op delete   id: on the status screen, pick that Feeder, the three-dots menu, Delete, the confirmation (test110)
 *   op usb      count (1), secs (10): the cable's setup port as the app opens it (UsbLink: ffff:fee0, CDC port 1;
 *               tests/test019): `ID` sent `count` times, one at a time; the first answer (id_line), answered / lost,
 *               each round trip's ms (median, max), ms_up from the start to the link up. The app itself must not hold
 *               the port (am instrument restarts its process)
 *   op alarm    steps, id: the failed-feeding alarm as a person meets it (tests/test125; the alarm itself comes from
 *               the server's push or `am broadcast -a com.feeder.setup.TEST_ALERT`, see FeedAlarm.TestTrigger): each
 *               step of `steps` in order: `ack` (waits up to secs for the full-screen alarm, taps I see it), `open`
 *               (the app opened on the Feeders screen with `id` picked, no alarm screen), `read`, `feed_again`,
 *               `all_clear` (the panel's button, then until its answer); after each a snapshot: alarm screen shown,
 *               panel shown, its title and text, the status text, ms
 *   op schedule id, steps: the Schedule screen (tests/test123): opens the app, picks that Feeder, Schedule, waits for
 *               the times read (ms_shown); then each step of `steps` (comma-separated) in order: `read`, `set:<row
 *               1-4>=HH:MM` (the row's time picker in its keyboard mode; a phone set to 12 h is refused), `flip:<row>`
 *               (its switch), `save` (Save, then until the Feeders screen or a failure text; ms each); after every step
 *               a snapshot: rows [{at, on}], status text, save_enabled, screen (schedule | feeders)
 *
 * Values are hex so any length and byte reaches the board unchanged; the passphrase is never logged or returned.
 */
@SuppressLint("MissingPermission")
@RunWith(AndroidJUnit4::class)
class BleOp {
    private val inst = InstrumentationRegistry.getInstrumentation()
    private val args: Bundle = InstrumentationRegistry.getArguments()
    private val ctx: Context = inst.targetContext
    private val bt = (ctx.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
    private val out = JSONObject()
    private val t0 = SystemClock.elapsedRealtime()

    private fun ms() = SystemClock.elapsedRealtime() - t0
    /* the arguments come in a JSON file (argsfile, pushed by tools/test-runner/phone.py and removed after the call):
     * on the command line adbd logged them, the Wi-Fi passphrase in hex included, into the phone's logcat (2026-10-30) */
    private val fileArgs = args.getString("argsfile")?.let { JSONObject(java.io.File(it).readText()) } ?: JSONObject()
    private fun arg(k: String, d: String) = fileArgs.optString(k, args.getString(k) ?: d)

    @Test
    fun run() {
        try {
            when (val op = arg("op", "")) {
                "scan" -> scan()
                "listen" -> listen()
                "unpair" -> unpair()
                "session" -> session()
                "app" -> app()
                "delete" -> delete()
                "schedule" -> schedule()
                "usb" -> usb()
                "alarm" -> alarm()
                else -> out.put("error", "unknown op '$op'")
            }
        } catch (e: Exception) {
            out.put("error", e.toString())
        }
        out.put("ms_total", ms())
        out.put("t0_epoch_ms", System.currentTimeMillis() - ms())   /* the phone's clock at t0: timelines with the board */
        inst.sendStatus(0, Bundle().apply { putString("result", out.toString()) })
    }

    private fun scan() {
        val q = LinkedBlockingQueue<ScanResult>()
        val cb = object : ScanCallback() {
            override fun onScanResult(type: Int, r: ScanResult) {
                q.offer(r)
            }
        }
        val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(SERVICE)).build()
        val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
        bt.bluetoothLeScanner.startScan(listOf(filter), settings, cb)
        val r = q.poll(arg("secs", "10").toLong(), TimeUnit.SECONDS)
        bt.bluetoothLeScanner.stopScan(cb)
        out.put("found", r != null)
        if (r != null) {
            out.put("name", r.scanRecord?.deviceName ?: r.device.name)
            out.put("address", r.device.address)
            out.put("rssi", r.rssi)
            out.put("ms", ms())
        }
    }

    /* every advertisement heard in `secs` (low-latency scan, every match reported): its time from the start (ms) and
     * RSSI. The gaps between them against the board's advertising interval say how many the phone misses (found
     * 2026-12-03: the sleeping board, 2 s interval, was found after 0.2 .. 7.9 s at -35 dBm) */
    private fun listen() {
        val seen = org.json.JSONArray()
        val cb = object : ScanCallback() {
            override fun onScanResult(type: Int, r: ScanResult) {
                synchronized(seen) { seen.put(org.json.JSONArray().put(ms()).put(r.rssi)) }
            }
        }
        val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(SERVICE)).build()
        val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
        bt.bluetoothLeScanner.startScan(listOf(filter), settings, cb)
        SystemClock.sleep(arg("secs", "20").toLong() * 1000)
        bt.bluetoothLeScanner.stopScan(cb)
        synchronized(seen) { out.put("seen", seen) }
    }

    private fun unpair() {
        val d = bt.getRemoteDevice(arg("address", ""))
        if (d.bondState != BluetoothDevice.BOND_NONE)
            d.javaClass.getMethod("removeBond").invoke(d)    /* no public API; the runner needs a clean phone */
        val until = SystemClock.elapsedRealtime() + 5000
        while (d.bondState != BluetoothDevice.BOND_NONE && SystemClock.elapsedRealtime() < until)
            SystemClock.sleep(100)
        out.put("bonded", d.bondState != BluetoothDevice.BOND_NONE)
    }

    /* every callback as an event on one queue: the session reads them in order */
    private data class Ev(val kind: String, val status: Int = 0, val value: ByteArray? = null, val uuid: UUID? = null)

    private fun session() {
        val d = bt.getRemoteDevice(arg("address", ""))
        val q = LinkedBlockingQueue<Ev>()
        val cb = object : BluetoothGattCallback() {
            override fun onConnectionStateChange(g: BluetoothGatt, status: Int, state: Int) {
                q.offer(Ev(if (state == BluetoothProfile.STATE_CONNECTED) "connected" else "disconnected", status))
            }
            override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) { q.offer(Ev("mtu", mtu)) }
            override fun onServicesDiscovered(g: BluetoothGatt, status: Int) { q.offer(Ev("services", status)) }
            override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) {
                q.offer(Ev("write", status, uuid = c.uuid))
            }
            override fun onDescriptorWrite(g: BluetoothGatt, dsc: BluetoothGattDescriptor, status: Int) { q.offer(Ev("ccc", status)) }
            override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) {
                q.offer(Ev("status", value = value))
            }
            @Deprecated("API < 33")
            override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
                @Suppress("DEPRECATION")
                if (Build.VERSION.SDK_INT < 33) q.offer(Ev("status", value = c.value))
            }
        }
        /* STATUS notifications that arrive while waiting for something else are kept, not dropped: the board
         * notifies SAVED inside the commit write, before its write response (tests/test040, 2026-10-28) */
        val early = ArrayDeque<Ev>()
        fun next(kind: String, secs: Long): Ev? {
            if (kind == "status" && early.isNotEmpty()) return early.removeFirst()
            val until = SystemClock.elapsedRealtime() + secs * 1000
            while (true) {
                val left = until - SystemClock.elapsedRealtime()
                val e = q.poll(maxOf(left, 0), TimeUnit.MILLISECONDS) ?: return null
                if (e.kind == kind) return e
                if (e.kind == "status") early.addLast(e)
                if (e.kind == "disconnected") { out.put("disconnected_ms", ms()); return null }
            }
        }
        val gatt = d.connectGatt(ctx, false, cb, BluetoothDevice.TRANSPORT_LE)
        try {
            if (next("connected", 15) == null) { out.put("error", "no connection"); return }
            out.put("connect_ms", ms())
            when (arg("pair", "accept")) {      /* the board asks for encryption on connect: the system dialog */
                "accept" -> out.put("pair", pairDialog(d, "button1"))
                "cancel" -> out.put("pair", pairDialog(d, "button2"))
            }
            out.put("bond", d.bondState)
            out.put("pair_ms", ms())
            val mtu = arg("mtu", "247").toInt()
            if (mtu > 23) {
                gatt.requestMtu(mtu)
                out.put("mtu", next("mtu", 5)?.status ?: -1)
            }
            gatt.discoverServices()
            if (next("services", 10) == null) { out.put("error", "no services"); return }
            val svc = gatt.getService(SERVICE) ?: run { out.put("error", "no Feeder service"); return }
            val st = svc.getCharacteristic(STATUS)
            gatt.setCharacteristicNotification(st, true)
            val ccc = st.getDescriptor(CCC)
            if (Build.VERSION.SDK_INT >= 33)
                gatt.writeDescriptor(ccc, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE)
            else {
                @Suppress("DEPRECATION") ccc.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                @Suppress("DEPRECATION") gatt.writeDescriptor(ccc)
            }
            out.put("ccc", next("ccc", 5)?.status ?: -1)
            val writes = JSONArray()
            for (w in arg("writes", "").split(",").filter { it.isNotBlank() }) {
                val (name, hex) = w.split(":", limit = 2)
                val uuid = mapOf("ssid" to SSID, "psk" to PSK, "commit" to COMMIT)[name] ?: error("char $name")
                val c = svc.getCharacteristic(uuid)
                val v = hex.chunked(2).map { it.toInt(16).toByte() }.toByteArray()
                val ok = if (Build.VERSION.SDK_INT >= 33)
                    gatt.writeCharacteristic(c, v, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT) == BluetoothStatusCodes.SUCCESS
                else {
                    @Suppress("DEPRECATION") c.value = v
                    @Suppress("DEPRECATION") gatt.writeCharacteristic(c)
                }
                val e = if (ok) next("write", 10) else null
                writes.put(JSONObject().put("char", name).put("len", v.size).put("status", e?.status ?: -1).put("ms", ms()))
            }
            out.put("writes", writes)
            /* the STATUS notifications: progress, then a final state (saved or a failure); drop_at cuts the link */
            val drop = args.getString("drop_at")?.toInt(16)
            val states = JSONArray()
            val until = SystemClock.elapsedRealtime() + arg("secs", "90").toLong() * 1000
            while (SystemClock.elapsedRealtime() < until) {
                val e = next("status", maxOf((until - SystemClock.elapsedRealtime()) / 1000, 1)) ?: break
                val s = e.value!![0].toInt() and 0xff
                val detail = if (e.value.size >= 3) (e.value[1].toInt() and 0xff) or ((e.value[2].toInt() and 0xff) shl 8) else 0
                states.put(JSONObject().put("state", s).put("detail", detail).put("ms", ms()))
                if (s == drop) { gatt.disconnect(); out.put("dropped_at", s); break }
                if (s >= 0x04) break                  /* SAVED or a failure: final */
            }
            out.put("states", states)
        } finally {
            gatt.disconnect()
            gatt.close()
        }
    }

    private fun delete() {
        val ui = UiDevice.getInstance(inst)
        // UI Automator waits for an idle screen before each lookup (10 s by default): a screen that redraws often
        // (the setup list's live icons) cost 17 s to find a board (test102, 2026-11-08)
        androidx.test.uiautomator.Configurator.getInstance().waitForIdleTimeout = 300
        val pkg = ctx.packageName
        ctx.startActivity(ctx.packageManager.getLaunchIntentForPackage(pkg)!!.addFlags(
            android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK))
        // Delete is a rare action: pick the board, then the three-dots menu next to the action button (2026-11-07)
        val pick = ui.wait(Until.findObject(By.desc("pick ${arg("id", "")}")), 10000)
        out.put("found", pick != null)
        pick?.click() ?: return
        SystemClock.sleep(300)
        val more = ui.wait(Until.findObject(By.descStartsWith(ctx.getString(R.string.more))), 5000)   // its state after it
        out.put("more", more != null)
        more?.click() ?: return
        val item = ui.wait(Until.findObject(By.text(ctx.getString(R.string.delete))), 5000)
        out.put("menu", item != null)
        item?.click() ?: return
        val ok = ui.wait(Until.findObject(By.res("android", "button1")), 5000)
        out.put("confirmed", ok != null)
        ok?.click()
        ui.wait(Until.gone(By.res("android", "button1")), 2000)   // the dialog closed: no fixed 1 s (2026-11-09)
    }

    private fun alarm() {
        val ui = UiDevice.getInstance(inst)
        androidx.test.uiautomator.Configurator.getInstance().waitForIdleTimeout = 300
        val pkg = ctx.packageName
        fun <T> safe(d: T, f: () -> T): T = try { f() } catch (e: androidx.test.uiautomator.StaleObjectException) { d }
        fun text(res: String) = safe("") { ui.findObject(By.res(pkg, res))?.text ?: "" }
        fun snapshot(step: String, took: Long) = JSONObject().put("step", step).put("ms", took)
            .put("alarm_screen", safe(false) { ui.findObject(By.res(pkg, "alert_ack")) != null })
            .put("panel", safe(false) { ui.findObject(By.res(pkg, "alarm_panel")) != null })
            .put("title", text("alarm_title")).put("text", text("alarm_text")).put("status", text("status_text"))
        val snaps = JSONArray()
        for (step in arg("steps", "ack,read").split(",").map { it.trim() }.filter { it.isNotEmpty() }) {
            val start = ms()
            when (step) {
                "read" -> {}
                "ack" -> {
                    val b = ui.wait(Until.findObject(By.res(pkg, "alert_ack")), arg("secs", "20").toLong() * 1000)
                    if (b == null) { out.put("error", "no alarm screen"); break }
                    b.click()
                    ui.wait(Until.findObject(By.res(pkg, "mine_list")), 5000)
                    ui.wait(Until.findObject(By.res(pkg, "alarm_panel")), 12000)   // the list read from the server
                }
                "open" -> {
                    ctx.startActivity(android.content.Intent(ctx, MainActivity::class.java)
                        .putExtra(PushService.EXTRA_BOARD, arg("id", ""))
                        .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK))
                    ui.wait(Until.findObject(By.res(pkg, "mine_list")), 5000)
                    ui.wait(Until.findObject(By.res(pkg, "alarm_panel")), 12000)
                }
                "feed_again", "all_clear" -> {
                    val before = text("status_text")
                    val button = ui.findObject(By.res(pkg, step))
                    if (button == null) { out.put("error", "no $step button"); break }
                    button.click()
                    // its answer: the button on again with a new status text (15 s: the user-facing limit)
                    val until = SystemClock.elapsedRealtime() + 15000
                    while (SystemClock.elapsedRealtime() < until) {
                        val b = safe(null) { ui.findObject(By.res(pkg, step)) }
                        if ((b == null || b.isEnabled) && text("status_text") != before)
                            break
                        SystemClock.sleep(100)
                    }
                }
                else -> { out.put("error", "unknown step '$step'"); break }
            }
            snaps.put(snapshot(step, ms() - start))
        }
        out.put("snapshots", snaps)
    }

    private fun usb() {
        val lines = LinkedBlockingQueue<String>()
        val up = LinkedBlockingQueue<Boolean>()
        // UsbLink posts its callbacks to the main looper, which runs while this test thread waits
        val link = UsbLink(ctx, { lines.offer(it) }, { up.offer(it) })
        inst.runOnMainSync { link.start() }
        try {
            val isUp = up.poll(arg("secs", "10").toLong(), TimeUnit.SECONDS) == true
            out.put("up", isUp)
            out.put("ms_up", ms())
            if (!isUp) return
            val count = arg("count", "1").toInt()
            val rtt = mutableListOf<Long>()
            var lost = 0
            for (n in 1..count) {
                val t = SystemClock.elapsedRealtime()
                if (!link.write("ID")) { lost++; continue }
                var answer: String? = null
                val until = t + 2000
                while (answer == null && SystemClock.elapsedRealtime() < until) {
                    val l = lines.poll(until - SystemClock.elapsedRealtime(), TimeUnit.MILLISECONDS) ?: break
                    if (l.startsWith("ID ")) answer = l                 // STATUS lines may come in between
                }
                if (answer == null) { lost++; continue }
                if (!out.has("id_line")) out.put("id_line", answer)
                rtt.add(SystemClock.elapsedRealtime() - t)
            }
            out.put("answered", rtt.size)
            out.put("lost", lost)
            if (rtt.isNotEmpty()) {
                rtt.sort()
                out.put("ms_median", rtt[rtt.size / 2])
                out.put("ms_max", rtt.last())
            }
        } finally {
            inst.runOnMainSync { link.stop() }
        }
    }

    private fun schedule() {
        val ui = UiDevice.getInstance(inst)
        androidx.test.uiautomator.Configurator.getInstance().waitForIdleTimeout = 300
        val pkg = ctx.packageName
        fun <T> safe(d: T, f: () -> T): T = try { f() } catch (e: androidx.test.uiautomator.StaleObjectException) { d }
        ctx.startActivity(ctx.packageManager.getLaunchIntentForPackage(pkg)!!.addFlags(
            android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK))
        val pick = ui.wait(Until.findObject(By.desc("pick ${arg("id", "")}")), 10000)
        out.put("found", pick != null)
        pick?.click() ?: return
        val open = ui.wait(Until.findObject(By.res(pkg, "schedule").enabled(true)), 5000)
        open?.click() ?: run { out.put("error", "no Schedule button"); return }
        val t0 = ms()
        val loaded = ui.wait(Until.findObject(By.res(pkg, "schedule_time_1").enabled(true)), 15000)
        out.put("ms_shown", ms() - t0)
        if (loaded == null) { out.put("error", "times not read in 15 s"); return }
        fun snapshot(step: String, took: Long): JSONObject {
            val onSchedule = safe(false) { ui.findObject(By.res(pkg, "schedule_save")) != null }
            val rows = JSONArray()
            if (onSchedule)
                for (n in 1..4) safe(Unit) {
                    val at = ui.findObject(By.res(pkg, "schedule_time_$n"))?.contentDescription?.substringAfterLast(' ')
                    val on = ui.findObject(By.res(pkg, "schedule_on_$n"))?.isChecked
                    rows.put(JSONObject().put("at", at).put("on", on))
                }
            return JSONObject().put("step", step).put("ms", took).put("screen", if (onSchedule) "schedule" else "feeders")
                .put("rows", rows)
                .put("status", safe("") { ui.findObject(By.res(pkg, "status_text"))?.text ?: "" })
                .put("save_enabled", safe(false) { ui.findObject(By.res(pkg, "schedule_save"))?.isEnabled == true })
        }
        val snaps = JSONArray().put(snapshot("open", ms() - t0))
        for (step in arg("steps", "read").split(",").map { it.trim() }.filter { it.isNotEmpty() }) {
            val start = ms()
            when {
                step == "read" -> {}
                step.startsWith("flip:") -> ui.findObject(By.res(pkg, "schedule_on_${step.substringAfter(':')}"))?.click()
                    ?: run { out.put("error", "no row in '$step'"); return }
                step.startsWith("set:") -> {
                    val (row, hhmm) = step.substringAfter(':').split("=", limit = 2)
                    val (h, m) = hhmm.split(":")
                    ui.findObject(By.res(pkg, "schedule_time_$row"))?.click() ?: run { out.put("error", "no row in '$step'"); return }
                    // the picker's keyboard mode: two fields, no clock face to drag
                    ui.wait(Until.findObject(By.res("android", "toggle_mode")), 3000)?.click()
                        ?: run { out.put("error", "no time picker"); return }
                    val hour = ui.wait(Until.findObject(By.res("android", "input_hour")), 3000)
                        ?: run { out.put("error", "no hour field"); return }
                    if (ui.findObject(By.res("android", "am_pm_spinner")) != null) {
                        ui.pressBack()
                        out.put("error", "the phone is set to 12 h: set it to 24 h for the test")
                        return
                    }
                    hour.text = h
                    ui.findObject(By.res("android", "input_minute"))?.text = m
                    ui.findObject(By.res("android", "button1"))?.click()
                    ui.wait(Until.gone(By.res("android", "input_hour")), 3000)
                }
                step == "save" -> {
                    val before = safe("") { ui.findObject(By.res(pkg, "status_text"))?.text ?: "" }
                    ui.findObject(By.res(pkg, "schedule_save"))?.click() ?: run { out.put("error", "no Save"); return }
                    // done: the Feeders screen (saved), or Save back on with a new text (not saved)
                    val until = SystemClock.elapsedRealtime() + 20000
                    while (SystemClock.elapsedRealtime() < until) {
                        if (safe(false) { ui.findObject(By.res(pkg, "feed_now")) != null })
                            break
                        val save = safe(null) { ui.findObject(By.res(pkg, "schedule_save")) }
                        val text = safe("") { ui.findObject(By.res(pkg, "status_text"))?.text ?: "" }
                        if (save?.isEnabled == true && text != before)
                            break
                        SystemClock.sleep(100)
                    }
                }
                else -> { out.put("error", "unknown step '$step'"); return }
            }
            snaps.put(snapshot(step, ms() - start))
        }
        out.put("snapshots", snaps)
    }

    private fun app() {
        val ui = UiDevice.getInstance(inst)
        // UI Automator waits for an idle screen before each lookup (10 s by default): a screen that redraws often
        // (the setup list's live icons) cost 17 s to find a board (test102, 2026-11-08)
        androidx.test.uiautomator.Configurator.getInstance().waitForIdleTimeout = 300
        val pkg = ctx.packageName
        ctx.startActivity(ctx.packageManager.getLaunchIntentForPackage(pkg)!!.addFlags(
            android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TASK))
        val texts = JSONArray()
        var last = ""
        /* the app redraws while it is read: a stale object is retried on the next poll, never fatal (three setups
         * ended on one, test102 2026-10-30) */
        fun <T> safe(d: T, f: () -> T): T = try { f() } catch (e: androidx.test.uiautomator.StaleObjectException) { d }
        fun help() = safe("") { ui.findObject(By.res(pkg, "status_text"))?.text ?: "" }
        fun note() { val h = help(); if (h != last && h.isNotEmpty()) { last = h; texts.put(JSONObject().put("ms", ms()).put("help", h)) } }
        /* the screen scrolls: a view off it (Save without checking under a long message) is not in the UI tree until
         * scrolled to, and a tap during the scroll got lost (test102, 2026-10-30) */
        fun find(id: String): androidx.test.uiautomator.UiObject2? = safe(null) {
            ui.findObject(By.res(pkg, id)) ?: ui.findObject(By.scrollable(true))?.let { s ->
                for (dir in listOf(androidx.test.uiautomator.Direction.DOWN, androidx.test.uiautomator.Direction.UP))
                    if (s.scrollUntil(dir, Until.findObject(By.res(pkg, id))) != null) break
                ui.waitForIdle()
                ui.findObject(By.res(pkg, id))
            }
        }
        fun enabled(id: String) = safe(false) { find(id)?.isEnabled == true }
        /* the send runs while its button is off (finishSend turns it on again) */
        fun busy() = !enabled("send")
        /* two screens (2026-11-07): Feeders (status, no search) and Feeder setup (new devices only, it keeps looking);
         * with boards the app opens on the status screen: the three-lines menu's Setup opens the setup screen */
        val shown = SystemClock.elapsedRealtime() + 5000
        while (SystemClock.elapsedRealtime() < shown && safe(null) { ui.findObject(By.res(pkg, "feed_now")) } == null &&
               safe(null) { ui.findObject(By.res(pkg, "send")) } == null)
            SystemClock.sleep(100)
        if (safe(null) { ui.findObject(By.res(pkg, "feed_now")) } != null) {
            out.put("status_screen", true)
            for (attempt in 1..3) {
                safe(Unit) { ui.findObject(By.res(pkg, "nav_menu"))?.click() }
                safe(Unit) { ui.wait(Until.findObject(By.text(ctx.getString(R.string.nav_setup))), 3000)?.click() }
                if (ui.wait(Until.findObject(By.res(pkg, "send")), 3000) != null)
                    break
                out.put("setup_menu_taps", attempt + 1)
            }
            out.put("ms_status", ms())
        }
        val found = SystemClock.elapsedRealtime() + 15000
        /* the first board found is picked (the search goes on behind it since test102's timing work) */
        /* the list sits under the status block, below the fold on the phone: a view off the screen is not in the UI
         * tree, so find() scrolls to it; without that every setup waited the whole 15 s here (test102, 2026-11-08) */
        fun picked() = safe(false) { find("devices")?.children?.any { it.isChecked } == true }
        while (SystemClock.elapsedRealtime() < found && !picked()) { note(); SystemClock.sleep(100) }
        note()
        out.put("found", safe(0) { ui.findObject(By.res(pkg, "devices"))?.childCount ?: 0 })
        out.put("ms_found", ms())
        fun hex(k: String) = arg(k, "").chunked(2).map { it.toInt(16).toByte() }.toByteArray().toString(Charsets.UTF_8)
        /* no setup screen: say what was on the screen instead of a NullPointerException (test110, 2026-11-04) */
        val ssidField = find("ssid")
        val pskField = find("password")
        if (ssidField == null || pskField == null) {
            val shown = safe("") { ui.findObjects(By.pkg(pkg)).mapNotNull { it.text?.takeIf { t -> t.isNotBlank() } }
                .take(12).joinToString(" | ") }
            out.put("error", "no setup screen; on screen: $shown")
            return
        }
        ssidField.text = hex("ssid")
        pskField.text = hex("psk")
        /* no pressBack: setting the text opens no keyboard, and Back closed the app (2026-10-30) */
        val pressed = mutableListOf<String>()
        /* the send watched to its end (Send, or the menu's Save without checking) */
        fun waitSend() {
            val until = SystemClock.elapsedRealtime() + arg("secs", "150").toLong() * 1000
            var lastSeen = SystemClock.elapsedRealtime()
            while (SystemClock.elapsedRealtime() < until) {
                note()
                /* the phone sent the app to the background a second after pairing (Samsung, test102 2026-11-01): it
                 * went on to Done unseen; brought back to the front, not restarted */
                if (ui.findObject(By.pkg(pkg)) != null)
                    lastSeen = SystemClock.elapsedRealtime()
                else if (SystemClock.elapsedRealtime() - lastSeen > 3000 && ui.findObject(By.res("android", "button1")) == null) {
                    out.put("brought_back", ms())
                    ctx.startActivity(ctx.packageManager.getLaunchIntentForPackage(pkg)!!.addFlags(
                        android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_REORDER_TO_FRONT))
                    lastSeen = SystemClock.elapsedRealtime()
                }
                safe(Unit) {   /* the dialog can go between finding and pressing; a PIN dialog is the app's to fill */
                    if (ui.findObject(By.clazz("android.widget.EditText").pkg("com.android.settings")) == null)
                        ui.findObject(By.res("android", "button1"))?.let { pressed.add("'${it.text}'@${ms()}"); it.click(); SystemClock.sleep(500) }
                }
                /* a final result ends it too: after Done the app goes to the Feeders screen (2026-11-08), which has
                 * no Send button, and busy() read true until the op's timeout - every setup timed ~48 s for ~7 s
                 * (2026-11-09) */
                val h = help()
                if (h.startsWith("Done.") || h.startsWith("Saved without checking.")) break
                if (!busy()) break   /* finishSend: the send is over */
                SystemClock.sleep(200)
            }
            note()
        }
        fun press(button: String) {
            /* the app answers a tap at once (buttons off or a new help text): else the tap was lost, tap again */
            for (attempt in 1..3) {
                val before = help()
                safe(Unit) { find(button)?.click() }
                val seen = SystemClock.elapsedRealtime() + 2000
                while (SystemClock.elapsedRealtime() < seen && !busy() && help() == before)
                    SystemClock.sleep(100)
                if (busy() || help() != before)
                    break
                out.put("taps_$button", attempt + 1)
            }
            waitSend()
        }
        press("send")
        // Save without checking is a rare action: the setup screen's three-dots menu (2026-11-07)
        var item: androidx.test.uiautomator.UiObject2? = null
        // not find(): an invisible menu is not in the tree, and find() would scroll the whole screen looking for it
        // only after a check that did not end in Done (it is offered then); a Back on the Done screen left it (test110)
        val menuButton = if (help().startsWith("Done")) null else safe(null) { ui.findObject(By.res(pkg, "setup_more")) }
        if (menuButton != null) {
            safe(Unit) { menuButton.click() }
            item = ui.wait(Until.findObject(By.text(ctx.getString(R.string.save_anyway))), 2000)
        }
        val offered = item != null
        out.put("save_anyway", offered)
        if (offered && arg("anyway", "") == "1") {
            out.put("ms_anyway", ms())
            safe(Unit) { item?.click() }
            val seen = SystemClock.elapsedRealtime() + 2000     // the send starts (Send turns off)
            while (SystemClock.elapsedRealtime() < seen && !busy()) SystemClock.sleep(100)
            waitSend()
        } else if (item != null)
            ui.pressBack()   // the open menu closed again (only a menu that is open)

        /* hold: the screen watched this long after the send (the board back on the cable after Done, test104): the
         * op's end ends the app's process, and a plug then starts a new one */
        val held = SystemClock.elapsedRealtime() + arg("hold", "0").toLong() * 1000
        while (SystemClock.elapsedRealtime() < held) { note(); SystemClock.sleep(200) }
        out.put("pairing", pressed.joinToString("+"))
        out.put("help", texts)
        out.put("ms_end", ms())
    }

    /* the system pairing dialog: press android:id/button1 (pair) or button2 (cancel) - by id, not by text: the
     * user's phone runs a Russian UI and the English texts never matched (tests/test040, 2026-10-28). Android shows
     * a notification instead of the dialog when the request comes while another app is in front: tap it first. */
    private fun pairDialog(d: BluetoothDevice, button: String): String {
        val ui = UiDevice.getInstance(inst)
        // UI Automator waits for an idle screen before each lookup (10 s by default): a screen that redraws often
        // (the setup list's live icons) cost 17 s to find a board (test102, 2026-11-08)
        androidx.test.uiautomator.Configurator.getInstance().waitForIdleTimeout = 300
        /* Samsung asks twice for one Secure Connections pairing: press every dialog until the bond is there or gone;
         * returning after the first press left the second open and the board's SMP timed out (tests/test040) */
        val until = SystemClock.elapsedRealtime() + 25000
        var shade = false
        val pressed = mutableListOf<String>()
        while (SystemClock.elapsedRealtime() < until) {
            if (d.bondState == BluetoothDevice.BOND_BONDED) return "bonded after ${pressed.joinToString("+")}"
            if (pressed.isNotEmpty() && d.bondState == BluetoothDevice.BOND_NONE) {
                SystemClock.sleep(1500)         /* cancelled or failed: give the board its disconnect */
                return "not bonded after ${pressed.joinToString("+")}"
            }
            val b = ui.wait(Until.findObject(By.res("android", button)), 1000)
            /* passkey entry (since 2026-11-01): the PIN typed, as the app enters it; no PIN: cancelled */
            val field = ui.findObject(By.clazz("android.widget.EditText").pkg("com.android.settings"))
            if (b != null && field != null && button == "button1") {
                val pin = arg("pin", "")
                if (pin.isEmpty()) {
                    ui.findObject(By.res("android", "button2"))?.click()
                    pressed.add("'no PIN: cancel'")
                } else {
                    field.text = pin
                    SystemClock.sleep(300)
                    b.click()
                    pressed.add("'PIN'")
                }
                ui.wait(Until.gone(By.res("android", button)), 1000)   // this dialog closed (no fixed 0.5 s)
                continue
            }
            if (b != null) {
                pressed.add("'${b.text}'")
                b.click()
                ui.wait(Until.gone(By.res("android", button)), 1000)   // this dialog closed (no fixed 0.5 s)
                continue
            }
            if (!shade && pressed.isEmpty() && SystemClock.elapsedRealtime() > until - 22000) {
                shade = true
                ui.openNotification()
                ui.wait(Until.findObject(By.text(Pattern.compile("(?i).*([0-9A-F]{12}|pair|сопряж|подключ).*"))), 2000)?.click()
                    ?: ui.pressBack()
            }
        }
        return if (pressed.isEmpty()) "no dialog" else "still bonding after ${pressed.joinToString("+")}"
    }

    companion object {
        val SERVICE: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000001")
        val SSID: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000002")
        val PSK: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000003")
        val COMMIT: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000004")
        val STATUS: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000005")
        val CCC: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
    }
}
