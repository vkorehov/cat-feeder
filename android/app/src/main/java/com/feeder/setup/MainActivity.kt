package com.feeder.setup

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.bluetooth.BluetoothAdapter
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
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.Typeface
import android.hardware.usb.UsbManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.ParcelUuid
import android.os.SystemClock
import android.text.InputType
import android.util.Log
import android.view.View
import android.view.WindowInsets
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.RadioButton
import android.widget.RadioGroup
import android.widget.TextView
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

/** the signal as 1-4 bars, everywhere the app shows it */
fun barCount(dbm: Int) = when {
    dbm >= -60 -> 4
    dbm >= -70 -> 3
    dbm >= -80 -> 2
    else -> 1
}

/**
 * Sets the Wi-Fi network of a Feeder over the USB cable or BLE (firmware/bl616_setup/ble_pairing.h; SOFTWARE.md). Test
 * references dated before 2026-11-25, and test040, are runs on an earlier board with the same app and setup firmware.
 *
 * The board's setup firmware advertises the provisioning service. The app scans for that service, connects, pairs (LE
 * Secure Connections passkey entry: the app gets the board's PIN from the server right before it pairs and enters it
 * itself; the app holds no secret, a phone without it cannot pair), subscribes to STATUS, then writes SSID, passphrase
 * and commit. Commit 0x01 makes the board join the network, get an address and reach the internet and the Feeder
 * server before it stores anything; STATUS reports each step and the result (firmware/bl616_common/wifi_check_calc.h).
 * STATUS is the board's state for the commit's attempt id: read once a second as well, so a lost notification only
 * delays the answer; after a lost link (or Bluetooth off) the app reconnects and reads it (and asks the server whether
 * the board checked in on the new network), and never claims what the board did without it. A failed connect is
 * retried. Commit 0x02 stores without checking, for a board set up out of reach of its network.
 *
 * The USB cable first (DESIGN.md 3.4a: USB > BLE): a Feeder plugged into the phone (phone = USB host)
 * is the BL616's own USB device ffff:fee0, its CDC port 1 the setup lines (UsbLink.kt): ID, then PIN (the server's, as
 * for BLE), SSID and PSK in hex, COMMIT, and STATUS lines with the same states as the BLE characteristic; no pairing.
 * A board answering `ID ... main` (the main firmware) gets PIN and SETUP first, switches to the setup firmware and
 * comes back. The plug launches the app (default handler) on the setup screen with the cable's board picked; it shows
 * with a USB icon only while the link is up.
 *
 * Four screens: Feeders (status: every Feeder on this server - each allowed phone sees them all, user 2026-12-04 -
 * BuildConfig.SERVER, GET /v1/devices every 10 s; no Bluetooth search), Feeder setup (new boards only, one continuous BLE
 * scan and the cable, the nearest one offered), Change Wi-Fi (one of mine: only the network, PUT
 * /v1/devices/<id>/wifi, taken at its next check-in) and Schedule (its four feeding times, Schedule.kt). The server is
 * the one source of truth: the app stores no list; the server registers the phone as a board's user when it issues the
 * PIN, and a delete goes to the server (the board back in setup when no user is left). An empty list answered by the server opens the setup screen (a list not read: a spinner). Each board advertises its device ID and a flags byte (scan response,
 * manufacturer data, company 0xFFFF: the BL616's factory MAC, bit 0 a stored network, bit 1 USB power, then the
 * battery in 20 mV steps). The app never stores Wi-Fi credentials. The SSID is not secret: each board reports its
 * network with every check-in and the server passes it on, so the list shows it and Change Wi-Fi starts from it; the
 * passphrase is never shown. A deleted board never comes back by itself: only a new setup brings it back.
 */
@SuppressLint("MissingPermission") // every Bluetooth call runs after permissionsGranted()
class MainActivity : Activity() {

    private companion object {
        // the Feeder's UUID base (SOFTWARE.md, BLE): its own UUIDs, so another app on the same GATT protocol
        // and this one never see each other's boards
        val SERVICE: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000001")
        val SSID: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000002")
        val PSK: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000003")
        val COMMIT: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000004")
        val STATUS: UUID = UUID.fromString("4644a000-4645-4544-4552-000000000005")
        val CCC: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
        const val COMMIT_CHECK: Byte = 1
        const val COMMIT_UNCHECKED: Byte = 2
        // STATUS states, as in firmware/bl616_common/wifi_check_calc.h
        const val WIFI_CHK_IDLE = 0x00
        const val WIFI_CHK_JOINING = 0x01
        const val WIFI_CHK_ADDRESS = 0x02
        const val WIFI_CHK_INTERNET = 0x03
        const val WIFI_CHK_SAVED = 0x04
        const val WIFI_CHK_NOT_FOUND = 0x10
        const val WIFI_CHK_WRONG_PASSWORD = 0x11
        const val WIFI_CHK_JOIN_FAILED = 0x12
        const val WIFI_CHK_NO_ADDRESS = 0x13
        const val WIFI_CHK_NO_DNS = 0x14
        const val WIFI_CHK_NO_INTERNET = 0x15
        const val WIFI_CHK_CAPTIVE = 0x16
        const val WIFI_CHK_BUSY = 0x17
        const val WIFI_CHK_SAVE_FAILED = 0x18
        const val WIFI_CHK_NO_API = 0x19     // the internet works, the Feeder server does not answer (detail: HTTP status)
        const val TAG = "FeederSetup"
        const val MTU = 247              // the longest value, a 63-byte passphrase, in one write
        const val SCAN_MS = 10_000L           // no board by then: the setup screen says how to bring one
        const val SEND_TIMEOUT_MS = 60_000L   // per step: pairing (the user reads and accepts), each check step
        const val POLL_MS = 1_000L            // STATUS read while the check runs: a notification can be lost (test102)
        const val SWAP_DB = 6                 // a new board this much stronger replaces the shown one (one setup at a time)
        const val CONNECT_TRIES = 3           // connects before a failure is shown: Android's GATT 133 is common (test105)
        // a board on battery: its setup firmware sleeps between 2 s adverts and the phone's 5 s direct connect missed it
        // three times in a row (status 133 x 3, 27.6 s, then the failure; tests/test119 --battery 2026-11-20): two more
        // tries, inside DESIGN.md 9.1's battery exception to the 15 s rule
        const val CONNECT_TRIES_BATTERY = 5
        const val RETRY_MS = 500L
        const val RECONCILE_MS = 20_000L      // reconnecting after a lost link to read what the board did
        const val REQUEST_PERMISSIONS = 1
        const val REQUEST_ENABLE_BT = 2
        const val REQUEST_NOTIFY = 3
        const val REQUEST_ALL = 4
        const val STEP_PLUG = 1
        const val STEP_FIND = 2
        const val STEP_WIFI = 3
        const val STEP_SAVE = 4
        const val STEP_DONE = 5
        const val UNPAIR_MS = 5_000L          // the phone removes an old bond
        const val USB_TAG = "usb"             // the board on the USB cable, in the lists where a BLE address would be
        const val TEST_PLUG = "com.feeder.setup.TEST_PLUG"       // debug builds: a simulated plug (FakeBoard.kt)
        const val TEST_UNPLUG = "com.feeder.setup.TEST_UNPLUG"
        const val USB_ID_TRIES = 10          // ID asked once a second until the setup port answers
        // the periods; a debug build on the bench runs them 3x faster (`adb shell settings put global
        // feeder_fast_timing 1`): the tests wait for the app's refreshes, not real-time (2026-11-07)
        const val TICK_MS = 10_000L           // the status screen's presence read from the server
        const val RETRY_FIRST_MS = 1_000L     // a failed presence read asked again: the network of a phone just woken
        const val RETRY_LATER_MS = 3_000L     // comes back within seconds; from FAILS_SHOWN on, while the app is in front
        const val FAILS_SHOWN = 3             // failed reads in a row before the rows say "Status unknown"
        const val LOOK_MS = 2_000L            // the setup screen's look at its list
        const val UNSEEN_MS = 45_000L         // a board not advertising for this long leaves the setup list
    }

    private lateinit var steps: List<TextView>
    private lateinit var stepTexts: List<String>
    private lateinit var setupStatus: StatusBlock   // the status blocks under the action rows (StatusBlock.kt)
    private lateinit var mainStatus: StatusBlock
    private lateinit var sendButton: Button
    private lateinit var setupMore: android.widget.ImageButton
    // the setup screen's rare action (its three-dots menu): Save without checking after a check that may have failed
    // only where the board is now
    private var anywayOffered = false
    private lateinit var devices: RadioGroup
    private lateinit var ssidField: EditText
    private lateinit var passwordField: EditText
    private lateinit var statusPanel: View
    private lateinit var setupPanel: View
    private lateinit var mineList: LinearLayout
    private lateinit var pendingList: TextView
    private lateinit var more: android.widget.ImageButton
    private lateinit var feedNowButton: Button
    // the History screen: the picked board's latest feedings (server), read again every 10 s while it is open
    private lateinit var historyPanel: View
    private lateinit var historyList: LinearLayout
    private lateinit var historyStatus: StatusBlock
    private val historian = Handler(Looper.getMainLooper())
    private var historyFor = ""          // the board whose feedings are shown ("": the screen is closed)
    private var historyShown = ""        // what the list shows: rebuilt only for a change
    private lateinit var scheduleButton: Button
    // the Schedule screen (DESIGN.md 9.1, 11): its four rows (time, switch), Save, its status block
    private lateinit var schedulePanel: View
    private lateinit var scheduleTimes: List<TextView>
    private lateinit var scheduleOns: List<android.widget.Switch>
    private lateinit var schedulePortions: List<android.widget.Switch>    // on = big
    private lateinit var scheduleSave: Button
    private lateinit var scheduleStatus: StatusBlock
    private val scheduler = Handler(Looper.getMainLooper())   // the Schedule screen's reads
    private var scheduleFor = ""         // the board whose schedule is open ("": the screen is closed)
    private var slots = Schedule.DEFAULT // what the rows show
    private var scheduleLoaded = false   // read from the server (or its 404): the rows can be changed
    private var scheduleDirty = false    // changed here and not saved: a refresh does not overwrite it
    private var scheduleStored = false   // the server holds one (else the default is shown)
    private var scheduleSaving = false
    private var scheduleNote = ""        // the last failure, shown until the next change or save

    private val main = Handler(Looper.getMainLooper())
    private val adapter: BluetoothAdapter? by lazy {
        (getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
    }
    private val found = LinkedHashMap<String, Pair<BluetoothDevice, String>>()   // address -> device, name
    private val seen = HashMap<String, Long>()       // address -> last advertisement (elapsedRealtime ms)
    private val ids = HashMap<String, String>()   // address -> device ID from the advertisement
    private val stored = HashMap<String, Boolean>()   // address -> the board has a Wi-Fi network (flags bit 0)
    private val usbPower = HashMap<String, Boolean>()   // address -> the board has USB power (flags bit 1)
    // device ID -> its battery (DESIGN.md 7): the board's last reading on battery (mV) and USB power (charging), from
    // whichever channel told last: the server (check-in), the BLE advertisement
    private val batteryMv = HashMap<String, Int>()
    private val charging = HashMap<String, Boolean>()
    private val rssi = HashMap<String, Int>()   // address -> the last advertisement's signal (dBm)
    private val rowLogged = HashMap<String, String>()   // address -> the power and bars last logged (test108)
    private val rowDrawn = HashMap<String, String>()    // address -> the power, bars and battery its row shows
    private val rowDrawnAt = HashMap<String, Long>()    // address -> when its row was last redrawn
    private val ticker = Handler(Looper.getMainLooper())   // the status screen's refresh; main's callbacks get cleared
    private val looker = Handler(Looper.getMainLooper())   // the setup screen's search
    private var onStatus = false
    private var changeFor = ""           // the Change Wi-Fi screen's board ("": the setup screen)
    private val changeOnly get() = changeFor.isNotEmpty()
    private val ssids = HashMap<String, String>()   // device ID -> the network it checked in from (server; not kept)
    /* the server is the one source of truth (DESIGN.md 6.3): this phone's boards are the server's list, held here
     * only in memory, never stored on the phone */
    private var mine = JSONObject()
    private var loaded = false                       // the server answered with its list at least once in this activity
    private var fails = 0                            // presence reads failed in a row (loadMine)
    private var loadSeq = 0                          // the newest read asked: an older one's late answer is dropped
    private var front = false                        // between onResume and onPause
    private val phoneId by lazy { PushService.phoneId(this) }   // the phone as the server knows its user
    private var selected = ""                        // the Feeder picked on the status screen (radio)
    private var rows = listOf<Triple<String, String, String>>()   // the remembered ones: ID, name, presence line
    private val online = HashMap<String, Boolean>()   // device ID -> the server sees it online (a Wi-Fi icon)
    private val nextAt = HashMap<String, Long>()      // device ID -> its next check-in due (unix s, server), 0 unknown
    private val pend = HashMap<String, org.json.JSONArray>()   // device ID -> what waits for its check-ins (server)
    private val alarms = HashMap<String, Pair<String, Long>>() // device ID -> its open alarm: reason, when (server)
    private val offlineSince = HashMap<String, Long>()  // device ID -> its last contact once a check-in is overdue (server)
    private val missedFeeds = HashMap<String, Int>()    // device ID -> feedings in a row not given (server)
    private val batteryLow = HashMap<String, Boolean>() // device ID -> its battery low on the cell (server)
    // The server's state machine per device (DESIGN.md 9.4; user 2026-11-27: "drive UI buttons from server", "base on
    // device state machine"): its state (shutdown, empty, stuck, offline, battery_low, ok, new) and the actions it
    // offers there (feed, dismiss, setup). The card, the buttons and the notifications follow these, nothing is
    // worked out here; absent (an older server): the app's own reading of the alarm, as before
    private val devState = HashMap<String, String>()
    private val devActions = HashMap<String, Set<String>>()

    private fun may(id: String, action: String) = devActions[id]?.contains(action)
    private var resetup = ""                         // an offline board of mine the setup screen may list (Set up again)
    private var shown = ""                           // what the list shows now: rebuilt only when it changes
    private var shownRows = ""                       // the rows' part of it (render())
    private var scanning = false
    private var step = STEP_PLUG

    // one send at a time
    private var gatt: BluetoothGatt? = null
    private var boardName = ""
    private var boardId = ""             // "" for a board that advertises no ID: not remembered
    private var checked = true           // this send asks the board to check the network first
    private var committed = false        // commit written: STATUS reports from here on
    private var lastState = -1           // the last STATUS state shown: a read repeating it changes nothing
    private var sending = false
    private var device: BluetoothDevice? = null
    private var attempt = 0              // this send's id in COMMIT; STATUS answers for it
    private var planned = listOf<Pair<UUID, ByteArray>>()
    private var tries = 0                // connects of this send before the commit
    private var reconciling = false      // the link was lost after the commit: reconnecting to read STATUS
    private var commitAt = 0L            // elapsedRealtime of the commit: the server's check-in must be newer
    private var held = false             // a send's result on the screen: a board leaving the list does not replace it
    private var heldFor = ""            // the row (address or USB_TAG) of that send: the same board found again keeps it
    private var firstRead = false        // the first STATUS after a reconnect decides
    private var adapterReceiver: BroadcastReceiver? = null
    private var ssidText = ""
    private var writes = ArrayDeque<Pair<UUID, ByteArray>>()
    private var bondReceiver: BroadcastReceiver? = null
    private var pinReceiver: BroadcastReceiver? = null
    private var pin = ""                 // this send's pairing PIN, from the server (never stored)
    private var settingsOpened = false   // the denied-permission link opened Android's settings
    private var pinAdded = ""            // the board this send's PIN fetch made one of mine: taken back if it fails
    private var discovered = false       // services discovered on this connection
    private var bonded = false           // and encrypted: the writes can start

    // the USB cable (UsbLink.kt)
    private lateinit var usbLink: UsbLink
    private val usbTimer = Handler(Looper.getMainLooper())   // main's callbacks get cleared by every scan stop
    private var usbId = ""               // the board on the cable (its ID answer), "" when none
    private var usbStored = false        // it has a network stored
    private var usbMain = false          // the main firmware answers (ID's last field): SETUP first, then the setup's lines
    private var usbSwitching = false     // SETUP answered OK: the link goes and comes back with the setup firmware
    private var usbLater = ArrayDeque<String>()   // the setup firmware's lines, sent after the switch; never logged
    private var viaUsb = false           // this send goes over the cable
    private var usbSteps = ArrayDeque<String>()   // the lines still to send; never logged (credentials)
    private var usbAwait: String? = null // the command whose answer is awaited
    private var usbIdTries = 0           // IDs asked on this link
    private var usbOn = false            // the cable is watched: only while the setup screen is open

    private var timeScale = 1L                // 3: fast timing for the bench tests (debug builds only)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (BuildConfig.DEBUG && android.provider.Settings.Global.getInt(contentResolver, "feeder_fast_timing", 0) == 1) {
            timeScale = 3L
            Log.i(TAG, "fast timing (bench)")
        }
        setContentView(R.layout.activity_main)
        steps = listOf(R.id.step1, R.id.step2, R.id.step3, R.id.step4).map { findViewById(it) }
        stepTexts = steps.map { it.text.toString() }
        setupStatus = StatusBlock(findViewById(R.id.setup_status))
        mainStatus = StatusBlock(findViewById(R.id.main_status))
        statusPanel = findViewById(R.id.status_panel)
        setupPanel = findViewById(R.id.setup_panel)
        mineList = findViewById(R.id.mine_list)
        pendingList = findViewById(R.id.pending_list)
        more = findViewById(R.id.more)
        feedNowButton = findViewById(R.id.feed_now)
        feedNowButton.setOnClickListener { if (selected.isNotEmpty()) feedNow(selected) }
        historyPanel = findViewById(R.id.history_panel)
        historyList = findViewById(R.id.history_list)
        historyStatus = StatusBlock(findViewById(R.id.history_status))
        scheduleButton = findViewById(R.id.schedule)
        scheduleButton.setOnClickListener { if (selected.isNotEmpty()) openSchedule(selected) }
        schedulePanel = findViewById(R.id.schedule_panel)
        scheduleTimes = listOf(R.id.schedule_time_1, R.id.schedule_time_2, R.id.schedule_time_3, R.id.schedule_time_4)
            .map { findViewById(it) }
        scheduleOns = listOf(R.id.schedule_on_1, R.id.schedule_on_2, R.id.schedule_on_3, R.id.schedule_on_4)
            .map { findViewById(it) }
        scheduleTimes.forEachIndexed { n, v -> v.setOnClickListener { pickTime(n) } }
        schedulePortions = listOf(R.id.schedule_portion_1, R.id.schedule_portion_2, R.id.schedule_portion_3,
                                  R.id.schedule_portion_4).map { findViewById(it) }
        val setPortion = { n: Int, portion: String ->
            if (slots[n].portion != portion) {
                slots = slots.mapIndexed { i, s -> if (i == n) s.copy(portion = portion) else s }
                scheduleDirty = true
                scheduleNote = ""
            }
            drawSchedule()
        }
        schedulePortions.forEachIndexed { n, sw ->
            sw.setOnClickListener { setPortion(n, if (sw.isChecked) Schedule.BIG else Schedule.SMALL) }
        }
        listOf(R.id.schedule_small_1, R.id.schedule_small_2, R.id.schedule_small_3, R.id.schedule_small_4)
            .forEachIndexed { n, id -> findViewById<View>(id).setOnClickListener { if (schedulePortions[n].isEnabled) setPortion(n, Schedule.SMALL) } }
        listOf(R.id.schedule_big_1, R.id.schedule_big_2, R.id.schedule_big_3, R.id.schedule_big_4)
            .forEachIndexed { n, id -> findViewById<View>(id).setOnClickListener { if (schedulePortions[n].isEnabled) setPortion(n, Schedule.BIG) } }
        scheduleOns.forEachIndexed { n, sw ->
            sw.setOnClickListener {
                slots = slots.mapIndexed { i, s -> if (i == n) s.copy(on = sw.isChecked) else s }
                scheduleDirty = true
                scheduleNote = ""
                drawSchedule()
            }
        }
        scheduleSave = findViewById(R.id.schedule_save)
        scheduleSave.setOnClickListener { saveSchedule() }
        scheduleStatus = StatusBlock(findViewById(R.id.schedule_status))
        findViewById<View>(R.id.feed_again).setOnClickListener {
            if (selected.isNotEmpty()) {
                if (problemOf(selected) == "offline") setupAgain(selected) else alarmAction(selected, true)
            }
        }
        findViewById<View>(R.id.all_clear).setOnClickListener { if (selected.isNotEmpty()) alarmAction(selected, false) }
        // the rare actions, one menu next to the action buttons (user 2026-11-07: no button or menu in the rows): the
        // feedings so far, a Wi-Fi change (through the server, at its next check-in), Delete; a new board: the app
        // menu's Setup
        more.setOnClickListener { v ->
            val id = selected
            android.widget.PopupMenu(this, v).apply {
                if (id.isEmpty())
                    return@setOnClickListener
                menu.add(R.string.history).setOnMenuItemClickListener { openHistory(id); true }
                menu.add(R.string.setup_change).setOnMenuItemClickListener { openSetup(id); true }
                menu.add(R.string.delete).setOnMenuItemClickListener { forget(id); true }
                show()
            }
        }
        sendButton = findViewById(R.id.send)
        setupMore = findViewById(R.id.setup_more)
        devices = findViewById(R.id.devices)
        ssidField = findViewById(R.id.ssid)
        passwordField = findViewById(R.id.password)

        // targetSdk 35 draws edge to edge: keep the content clear of the bars and the keyboard
        val root = findViewById<View>(R.id.root)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            root.setOnApplyWindowInsetsListener { v, insets ->
                val b = insets.getInsets(WindowInsets.Type.systemBars() or WindowInsets.Type.ime())
                v.setPadding(b.left, b.top, b.right, b.bottom)
                insets
            }
        }
        findViewById<CheckBox>(R.id.show_password).setOnCheckedChangeListener { _, show ->
            passwordField.inputType = InputType.TYPE_CLASS_TEXT or
                if (show) InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD else InputType.TYPE_TEXT_VARIATION_PASSWORD
            passwordField.setSelection(passwordField.text.length)
        }
        // a board leaving the list clears the pick: the last send's result stays (test105, 2026-11-09: the board finished
        // its check alone, left for the full firmware, and "Plug the Feeder in" replaced the answer); a pick shows help
        devices.setOnCheckedChangeListener { _, id ->
            if (id != -1 && pickedTag() != heldFor) held = false
            if (gatt == null && !sending && !held) wifiHelp()
        }
        sendButton.setOnClickListener { if (ready()) send(true) }
        setupMore.setOnClickListener { v ->
            android.widget.PopupMenu(this, v).apply {
                if (anywayOffered)
                    menu.add(R.string.save_anyway).setOnMenuItemClickListener { if (ready()) send(false); true }
                show()
            }
        }
        // the app's menu, the usual three lines (user 2026-11-07): the screens; not while a setup is sent
        findViewById<View>(R.id.nav_menu).setOnClickListener { v ->
            android.widget.PopupMenu(this, v).apply {
                if (known().length() > 0)        // no boards yet: Setup alone (user 2026-11-07)
                    menu.add(R.string.mine_title).setOnMenuItemClickListener { if (!sending) showStatus(); true }
                menu.add(R.string.nav_setup).setOnMenuItemClickListener { if (!sending) openSetup(null); true }
                show()
            }
        }
        Log.i(TAG, "phone $phoneId")      // the tests register this phone at the server by it
        // two screens (user 2026-11-07): the status of this phone's boards (the server's list, no Bluetooth or cable
        // search), and the setup screen that keeps looking for Feeders; an empty list answered by the server opens the setup at once
        // (loadMine), so does a Feeder plugged in (the plug opened the app)
        usbLink = UsbLink(this, ::onUsbLine, ::onUsbUp)
        val plug = IntentFilter(UsbManager.ACTION_USB_DEVICE_ATTACHED)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
            registerReceiver(plugReceiver, plug, Context.RECEIVER_EXPORTED)   // attach comes from the system
        else
            registerReceiver(plugReceiver, plug)
        if (BuildConfig.DEBUG) {          // the bench's simulated plug (FakeBoard.kt), from adb
            val t = IntentFilter().apply { addAction(TEST_PLUG); addAction(TEST_UNPLUG) }
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
                registerReceiver(testPlug, t, Context.RECEIVER_EXPORTED)
            else
                registerReceiver(testPlug, t)
        }
        PushService.register(this)        // the server can push the feeding alarm to this phone (DESIGN.md 11)
        when {
            intent.hasExtra(PushService.EXTRA_BOARD) -> showBoard(intent)
            intent.action == UsbManager.ACTION_USB_DEVICE_ATTACHED -> openSetup(null)
            else -> showStatus()
        }
        // the dialog first; with nothing left for it, the alarm's settings screens once per install (opening them on
        // every start would nag: the status line keeps its link)
        val prefs = getSharedPreferences("start", MODE_PRIVATE)
        if (!askAll() && !prefs.getBoolean("alert_asked", false))
            alertPermissions()
        prefs.edit().putBoolean("alert_asked", true).apply()
    }

    /** Back from a screen opened from Feeders (Schedule, History, Change Wi-Fi) goes back to Feeders; from Feeders and
     *  from the setup it leaves the app as before */
    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (!sending && (scheduleFor.isNotEmpty() || historyFor.isNotEmpty() || changeOnly))
            showStatus()
        else
            @Suppress("DEPRECATION") super.onBackPressed()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        when {
            intent.hasExtra(PushService.EXTRA_BOARD) -> if (!sending) showBoard(intent)
            intent.action != UsbManager.ACTION_USB_DEVICE_ATTACHED -> {}
            onStatus || scheduleFor.isNotEmpty() -> openSetup(null)   // opened again by a Feeder plugged in (singleTop)
            else -> usbLink.find()
        }
    }

    /** opened from the feeding alarm's "I see it" or a silence notice: the Feeders screen with that board picked (its
     *  alarm panel on top while the server has the alarm open) */
    private fun showBoard(i: Intent) {
        selected = i.getStringExtra(PushService.EXTRA_BOARD) ?: return
        Log.i(TAG, "opened for $selected")
        showStatus()
    }

    override fun onDestroy() {
        unregisterReceiver(plugReceiver)
        if (BuildConfig.DEBUG)
            unregisterReceiver(testPlug)
        stopUsb()
        ticker.removeCallbacksAndMessages(null)
        scheduler.removeCallbacksAndMessages(null)
        stopScan()
        finishSend(null)
        super.onDestroy()
    }

    // ---------------- the steps and the help box ----------------

    /** marks the steps before [current] done and [current] active, and says what to do now */
    private fun showText(current: Int, text: String, error: Boolean) {
        step = current
        steps.forEachIndexed { i, v ->
            val n = i + 1
            v.text = if (n < current) "✓ ${stepTexts[i]}" else stepTexts[i]
            v.setTextColor(getColor(when {
                n < current -> R.color.step_done
                n == current -> R.color.step_current
                else -> R.color.step_todo
            }))
            v.setTypeface(null, if (n == current) Typeface.BOLD else Typeface.NORMAL)
        }
        setupStatus.text.text = text
        // each screen change in the log: setup timings (tests/test102 timeline.py) and support; no passphrase in any text
        Log.i(TAG, "step $current${if (error) " error" else ""}: ${text.lineSequence().first()}")
        setupStatus.error(error)
    }

    private fun show(current: Int, res: Int, vararg args: Any) = showText(current, getString(res, *args), false)

    private fun problem(current: Int, res: Int, vararg args: Any) = showText(current, getString(res, *args), true)

    /** a denied permission: the message and a link to the app's page in Android's settings (user 2026-11-08: "app needs
     *  to help me to find setting again, with some link in status text, not only message"); after "don't allow" Android
     *  may not ask again, so the settings page is the way back. onResume goes on once it is allowed there */
    private fun deniedWithLink(current: Int, res: Int) {
        problem(current, res)
        val link = getString(R.string.open_settings)
        val text = android.text.SpannableStringBuilder(setupStatus.text.text).append("\n\n").append(link)
        text.setSpan(object : android.text.style.ClickableSpan() {
            override fun onClick(v: View) {
                settingsOpened = true
                Log.i(TAG, "settings opened for a permission")
                startActivity(Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                     android.net.Uri.parse("package:$packageName")))
            }
        }, text.length - link.length, text.length, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
        setupStatus.text.text = text
        setupStatus.text.movementMethod = android.text.method.LinkMovementMethod.getInstance()
    }

    // ---------------- permissions and Bluetooth on ----------------

    private fun neededPermissions(): Array<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S)
            arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        else
            arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION)

    private fun permissionsGranted() =
        neededPermissions().all { checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }

    /** true when scanning and connecting can start now; otherwise asks for what is missing */
    private fun ready(): Boolean {
        val a = adapter
        if (a == null) {
            problem(step, R.string.err_no_bluetooth)
            return false
        }
        if (!permissionsGranted()) {
            if (!askingAll)              // the start's request is open: its answer goes on (onRequestPermissionsResult)
                requestPermissions(neededPermissions(), REQUEST_PERMISSIONS)
            return false
        }
        if (!a.isEnabled) {
            problem(step, R.string.err_bluetooth_off)
            @Suppress("DEPRECATION")
            startActivityForResult(Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE), REQUEST_ENABLE_BT)
            return false
        }
        return true
    }

    private var note: Triple<String, String, Long>? = null   // the last action's answer for a board, until its time

    /** when a board's next check-in comes, in the phone's time zone and clock format (user 2026-11-07): "at
     *  21:52" (a date when not today), also when near or due; or unknown */
    private fun checkinAt(at: Long): String {
        val ms = at * 1000
        return when {
            at <= 0 -> getString(R.string.checkin_unknown)
            // always the time, also when near or due: it is known (user 2026-12-04: "any moment now"? "you know exact
            // time, you can calculate")
            else -> getString(R.string.checkin_at, android.text.format.DateUtils.formatDateTime(this, ms,
                android.text.format.DateUtils.FORMAT_SHOW_TIME or if (android.text.format.DateUtils.isToday(ms)) 0
                else android.text.format.DateUtils.FORMAT_SHOW_DATE or android.text.format.DateUtils.FORMAT_ABBREV_MONTH))
        }
    }

    /** the setup screen's three dots: there (keeping its place when empty) only when it has an item */
    private fun setupMenu() {
        setupMore.visibility = if (anywayOffered) View.VISIBLE else View.INVISIBLE
    }

    // ---------------- the feeding alarm's permissions (DESIGN.md 11), asked once a board is set up or the list first shows one ----------------

    private var askingAlert = false
    private var askingAll = false        // the start's one request for every permission is open (askAll)

    /** every permission the app needs, asked in ONE request at the start (user 2026-12-04: "always ask for
     *  notifications during install time", "all permissions at once, better UX"; a reinstall or a second phone sees
     *  its feeders from the server without a setup, so asking only after a setup never asked them): Bluetooth (or
     *  location before Android 12) and notifications together, then the alarm's two settings screens (full screen,
     *  Do Not Disturb, alertPermissions). Nothing missing: false */
    private fun askAll(): Boolean {
        val all = neededPermissions().toList() +
            if (Build.VERSION.SDK_INT >= 33) listOf(Manifest.permission.POST_NOTIFICATIONS) else emptyList()
        val missing = all.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isEmpty())
            return false
        askingAll = true
        requestPermissions(missing.toTypedArray(), REQUEST_ALL)
        return true
    }

    /** the first missing one asked for: notifications, then full screen (Android 14+), then Do Not Disturb access;
     *  again from onResume after each settings screen until all are there */
    private fun alertPermissions() {
        FeedAlarm.channel(this)
        askingAlert = true
        when {
            Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED ->
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQUEST_NOTIFY)
            !FeedAlarm.fullScreenAllowed(this) ->
                startActivity(Intent(android.provider.Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT,
                                     android.net.Uri.parse("package:$packageName")))
            !FeedAlarm.dndAccess(this) ->
                // the Feeder's own switch, not the list of every app (user 2026-12-04: "opened huge list of
                // permissions, can we target specific permission?"); a phone without that page: the list
                try {
                    startActivity(Intent("android.settings.NOTIFICATION_POLICY_ACCESS_DETAIL_SETTINGS",
                                         android.net.Uri.parse("package:$packageName")))
                } catch (e: android.content.ActivityNotFoundException) {
                    startActivity(Intent(android.provider.Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS))
                }
            else -> {
                askingAlert = false
                Log.i(TAG, "alert permissions all granted")
            }
        }
    }

    /** the list read now, not at the ticker's next turn: the app back in front (after the phone slept the ticker,
     *  which does not count sleep, was up to 10 s away and the last read may have failed without a network) */
    private fun refreshNow() {
        if (!onStatus)
            return
        fails = 0
        ticker.removeCallbacksAndMessages(null)
        tick()
    }

    override fun onPause() {
        front = false
        super.onPause()
    }

    /** the keyguard gone with the app already resumed behind it: no onResume then, the focus tells */
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus && front)
            refreshNow()
    }

    override fun onResume() {
        super.onResume()
        front = true
        refreshNow()
        Update.check(this)                   // a newer app on our server: offered at every open until installed (Update.kt)
        if (settingsOpened) {                // back from the settings link: go on when it was allowed there
            settingsOpened = false
            if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED &&
                !FeedAlarm.fullScreenAllowed(this))
                askingAlert = true
            if (!onStatus && permissionsGranted()) {
                setupStatus.text.movementMethod = null
                wifiHelp()
                if (ready())
                    keepLooking()
            }
        }
        if (askingAlert)
            alertPermissions()
        if (onStatus)
            render()                         // back from the notification settings: the line goes once allowed (the
                                             // permission is part of what render() compares; a resume with nothing
                                             // changed redraws nothing: tests/test109, 2026-12-02)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, results: IntArray) {
        if (requestCode == REQUEST_NOTIFY) {
            // denied: not asked again at once (a "don't allow" answers at once: it looped); the link instead
            if (Build.VERSION.SDK_INT >= 33 &&
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                askingAlert = false
                if (onStatus)                // the status text has its own "Turn on notifications" link
                    return render()
                return deniedWithLink(step, R.string.err_notify_permission)
            }
            alertPermissions()
            return
        }
        if (requestCode == REQUEST_ALL) {
            askingAll = false
            // notifications allowed: on to the alarm's settings screens; denied: the status keeps its link, the
            // setup its own (no second dialog: a "don't allow" answers at once and looped)
            if (Build.VERSION.SDK_INT < 33 ||
                checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)
                alertPermissions()
            if (onStatus)
                return render()
        } else if (requestCode != REQUEST_PERMISSIONS)
            return
        if (!permissionsGranted())
            return deniedWithLink(step, R.string.err_permission)
        wifiHelp()
        if (ready())
            keepLooking()            // no tap again: the setup screen looks by itself
    }

    @Deprecated("the Bluetooth switch answers here")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        @Suppress("DEPRECATION")
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQUEST_ENABLE_BT && adapter?.isEnabled == true) {
            wifiHelp()
            keepLooking()
        }
    }

    // ---------------- step 2: find ----------------

    private val scanCallback = object : ScanCallback() {
        override fun onScanResult(callbackType: Int, result: ScanResult) {
            main.post { addDevice(result) }
        }

        override fun onScanFailed(errorCode: Int) {
            main.post {
                stopScan()
                problem(findStep(), R.string.err_scan, errorCode)
            }
        }
    }

    /** the setup screen's search (user 2026-11-07: it keeps looking for BLE and USB): one Bluetooth scan for as
     *  long as the screen is open (Android drops an app that starts more than 5 in 30 s), and look() */
    private fun startScan() {
        val scanner = adapter?.bluetoothLeScanner ?: return problem(findStep(), R.string.err_bluetooth_off)
        stopScan()
        val filter = ScanFilter.Builder().setServiceUuid(ParcelUuid(SERVICE)).build()
        val settings = ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build()
        scanner.startScan(listOf(filter), settings, scanCallback)
        Log.i(TAG, "scan on")       // test106: never on the status screen
        scanning = true
        updateBusy()
        look(0)
    }

    /** every 2 s while the setup screen looks: a board not heard for 45 s leaves the list (a board on battery
     *  advertises in windows: not at every gap), the cable asked again, and after 10 s with nothing found how to
     *  bring one */
    private fun look(n: Int) {
        if (onStatus || sending)
            return
        val now = SystemClock.elapsedRealtime()
        for (a in found.keys.filter { now - (seen[it] ?: 0L) > UNSEEN_MS / timeScale }) {
            found.remove(a)
            devices.findViewWithTag<View>(a)?.let {
                if (it.id == devices.checkedRadioButtonId)
                    devices.clearCheck()        // the picked board gone: looking again, the spinner back
                devices.removeView(it)
            }
            updateBusy()
        }
        if (!usbLink.up)
            usbLink.find()
        if (n == (SCAN_MS / LOOK_MS).toInt() && devices.childCount == 0 && step != STEP_DONE && !usbReading())
            show(STEP_PLUG,                 // help, not an error: it goes on looking
                if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) R.string.help_none_found_location
                else R.string.help_none_found)
        looker.postDelayed({ look(n + 1) }, LOOK_MS / timeScale)
    }

    private fun stopScan() {
        looker.removeCallbacksAndMessages(null)
        if (scanning && permissionsGranted()) {
            adapter?.bluetoothLeScanner?.stopScan(scanCallback)
            Log.i(TAG, "scan off")
        }
        scanning = false
        updateBusy()
    }

    /* the signal as 1-4 bars, never the dB value on the screen; the value on a long press (user 2026-11-04) */

    private fun bars(dbm: Int) = when (barCount(dbm)) {
        4 -> R.drawable.ic_signal_4
        3 -> R.drawable.ic_signal_3
        2 -> R.drawable.ic_signal_2
        else -> R.drawable.ic_signal_1
    }

    private fun showDbm(address: String) {
        val dbm = rssi[address] ?: return
        Log.i(TAG, "dbm $dbm")   // test107: the long press
        android.widget.Toast.makeText(this, getString(R.string.signal_dbm, dbm), android.widget.Toast.LENGTH_SHORT).show()
    }

    /** one icon of a board's row: its picture, its description (screen readers, tests), its tooltip */
    private class RowIcon(val drawable: android.graphics.drawable.Drawable, val what: String, val tip: String? = null)

    /** a board's status icons, the same in every list (user 2026-11-07: "always same look and feel for radios"):
     *  Wi-Fi = present at the server (one of mine); the cable, or Bluetooth + its signal bars when in range; the
     *  battery filled to its charge, green on USB power, once anything about it is known (DESIGN.md 3.4a, 7) */
    private fun rowIcons(id: String, address: String?): List<RowIcon> {
        val icons = mutableListOf<RowIcon>()
        if (known().has(id) && online[id] == true)
            icons.add(RowIcon(getDrawable(R.drawable.ic_wifi)!!, getString(R.string.icon_wifi)))
        if (address == null && problemOf(id) != null)   // on Feeders: something to do about it (its card says what)
            // red here: the drawable itself is the notifications' white status bar icon, which was invisible on the
            // list and left an icon-wide gap between Wi-Fi and the battery (user 2026-12-08)
            icons.add(RowIcon(getDrawable(R.drawable.ic_alert)!!.mutate().apply { setTint(0xFFC62828.toInt()) },
                              getString(R.string.icon_problem)))
        if (address == USB_TAG)
            icons.add(RowIcon(getDrawable(R.drawable.ic_usb)!!, getString(R.string.icon_usb)))   // the link implies its power
        else if (address != null) {
            icons.add(RowIcon(getDrawable(R.drawable.ic_bluetooth)!!, getString(R.string.icon_bluetooth)))
            icons.add(RowIcon(getDrawable(bars(rssi[address] ?: -100))!!, getString(R.string.icon_signal)))
        }
        val chg = onUsbPower(id, address)
        val pct = batteryMv[id]?.let { BatteryIcon.percent(it) }
        // the battery once anything about it is known (in range, a level, or the server's `charging` alone: the
        // outline, test109 step 6)
        if (pct != null || address != null || charging.containsKey(id))
            // on USB power the reading is the charger's rail: the level is the last one on battery
            icons.add(RowIcon(BatteryIcon(pct, chg, resources.displayMetrics.density),
                              getString(if (chg) R.string.icon_plug else R.string.icon_battery),
                              when {
                                  pct == null && chg -> getString(R.string.battery_tip_charging_unknown)
                                  pct == null -> getString(R.string.battery_tip_unknown)
                                  chg -> getString(R.string.battery_tip_charging, pct)
                                  else -> getString(R.string.battery_tip, pct)
                              }))
        return icons
    }

    /** on USB power: the cable link, the advertisement's flag in range, else the server's `charging` */
    private fun onUsbPower(id: String, address: String?) = address == USB_TAG ||
        (address != null && usbPower[address] == true) || (address == null && charging[id] == true)

    /** the row's icons as one drawable after a radio's text (the setup list's RadioGroup takes only RadioButtons):
     *  the same icons and the same gaps as the status list's row */
    private fun iconStrip(id: String, address: String?): android.graphics.drawable.Drawable? {
        val icons = rowIcons(id, address).map { it.drawable }
        if (icons.isEmpty())
            return null
        // drawn side by side onto one bitmap: a layered drawable overlapped the battery (it has no width of its own)
        val px = (24 * resources.displayMetrics.density).toInt()
        val gap = (6 * resources.displayMetrics.density).toInt()
        val bmp = android.graphics.Bitmap.createBitmap(icons.size * (gap + px), px, android.graphics.Bitmap.Config.ARGB_8888)
        val canvas = android.graphics.Canvas(bmp)
        icons.forEachIndexed { n, d ->
            val x = gap + n * (gap + px)
            d.setBounds(x, 0, x + px, px)
            d.draw(canvas)
        }
        return android.graphics.drawable.BitmapDrawable(resources, bmp).apply { setBounds(0, 0, bmp.width, bmp.height) }
    }

    /** a status list radio: "serial · SSID" (the setup list: the serial only) */
    private fun deviceText(id: String) = listOfNotNull(id, ssids[id]?.takeIf { it.isNotEmpty() }).joinToString(" · ")

    private fun addDevice(r: ScanResult) {
        val d = r.device
        seen[d.address] = SystemClock.elapsedRealtime()
        val mfg = r.scanRecord?.getManufacturerSpecificData(0xFFFF)
        // every advertisement: the signal and the board's power change while it is listed (DESIGN.md 9.1); the
        // status screen shows them at its next refresh (every 10 s): a redraw per advertisement lost test110's taps
        rssi[d.address] = r.rssi
        usbPower[d.address] = mfg != null && mfg.size >= 7 && (mfg[6].toInt() and 2) != 0
        val devId = mfg?.takeIf { it.size >= 6 }?.copyOfRange(0, 6)?.joinToString("") { "%02X".format(it) }
        if (devId != null && mfg.size >= 8) {   // the battery in 20 mV steps, 0xFF none
            val b = mfg[7].toInt() and 0xFF
            if (b != 0xFF)
                batteryMv[devId] = b * 20
            charging[devId] = usbPower[d.address] == true
        }
        if (devId != null && !isMine(devId)) {
            // the setup row's power and signal, logged when they change (test108)
            val power = if (usbPower[d.address] == true) "plug" else "battery"
            val key = "$power ${barCount(r.rssi)}"
            if (rowLogged[d.address] != key) {
                rowLogged[d.address] = key
                Log.i(TAG, "setup row $devId power $power bars ${barCount(r.rssi)} rssi ${r.rssi}")
            }
        }
        if (found.containsKey(d.address)) {
            // the same row refreshed (its bars, power, battery) without a redraw of the list, and only when one of its
            // icons changed: redrawn at every advertisement (5 a second) the screen was never idle and each UI
            // Automator lookup waited 10 s for it (found after 17 s instead of 0.2 s, test102 2026-11-08)
            // and at most once a second: the bars flip 3 <-> 4 several times a second on the bench
            val drawn = "${usbPower[d.address]} ${barCount(r.rssi)} ${devId?.let { batteryMv[it] }}"
            val now = SystemClock.elapsedRealtime()
            if (rowDrawn[d.address] != drawn && now - (rowDrawnAt[d.address] ?: 0L) >= 1000) {
                rowDrawn[d.address] = drawn
                rowDrawnAt[d.address] = now
                devices.findViewWithTag<RadioButton>(d.address)?.let { rb ->
                    rb.setCompoundDrawablesRelative(null, null, iconStrip(ids[d.address] ?: "", d.address), null)
                }
            }
            return
        }
        // a Feeder is named by its serial everywhere (the device ID: USB serial number, BLE name, server; user
        // 2026-11-01: no prefix)
        val name = devId ?: r.scanRecord?.deviceName ?: d.name ?: d.address
        if (devId != null)
            ids[d.address] = devId
        // only new devices: a board set up from this phone is never listed (user 2026-11-07, DESIGN.md 9.1)
        if (devId != null && devId == usbId)
            return                          // on the cable: set up over USB, not listed twice
        if (devId != null && isMine(devId))
            return
        // one setup at a time, the nearest board (user 2026-11-08: "take strongest signal"): one row only; a new
        // board clearly stronger (SWAP_DB, against flapping) than the shown one takes its place before a send; the
        // cable's board always stays
        val shown = devices.findViewById<View>(devices.checkedRadioButtonId)
        if (shown != null) {
            val shownAt = shown.tag as? String
            if (sending || shownAt == USB_TAG || r.rssi < (rssi[shownAt] ?: -127) + SWAP_DB)
                return
            Log.i(TAG, "setup row swapped for a stronger board: ${r.rssi} dBm over ${rssi[shownAt]} dBm")
            found.remove(shownAt)
            devices.clearCheck()
            devices.removeView(shown)
        }
        stored[d.address] = mfg != null && mfg.size >= 7 && (mfg[6].toInt() and 1) != 0
        Log.i(TAG, "found $name id ${devId ?: "none"} creds ${if (stored[d.address] == true) 1 else 0}")   // test110
        found[d.address] = d to name
        devices.addView(RadioButton(this).apply {
            id = View.generateViewId()
            tag = d.address
            text = name               // the serial only: the setup list is for a new device (user 2026-11-07)
            setCompoundDrawablesRelative(null, null, iconStrip(name, d.address), null)
            setOnLongClickListener { showDbm(d.address); true }
        })
        // the first board is picked at once, the search goes on behind (another board nearby joins the list): waiting
        // for the whole Find took 10 s of the setup, then 1.7 s (test102); the cable's board takes the pick (USB > BLE)
        if (devices.checkedRadioButtonId == -1 && !sending)
            devices.check(devices.findViewWithTag<View>(d.address).id)
        updateBusy()
    }

    /** what to do now for the picked board; the hints say when the board has a network the app cannot show */
    private fun wifiHelp() {
        val tag = pickedTag()
        // the setup screen is for a new device: blank fields; Change Wi-Fi shows the network it is on (not secret) and
        // its password as dots (user 2026-11-07)
        ssidField.hint = getString(R.string.ssid)
        passwordField.hint = getString(if (changeOnly && ssids[changeFor] != null) R.string.hidden_password else R.string.password)
        when {
            changeOnly -> show(STEP_WIFI, R.string.help_change, changeFor, checkinAt(nextAt[changeFor] ?: 0))
            tag == USB_TAG -> show(STEP_WIFI, R.string.help_usb_wifi, usbId)
            tag == null && usbReading() -> show(STEP_FIND, R.string.help_usb_reading)   // plugged: step 1 done
            // nothing plugged or found yet: still step 1 (it went 2 -> 1 when the search's first 10 s ended, 2026-12-04)
            tag == null -> show(STEP_PLUG, R.string.help_plug)
            else -> show(STEP_WIFI, R.string.help_wifi)
        }
    }

    private fun pickedTag() = devices.findViewById<RadioButton>(devices.checkedRadioButtonId)?.tag as String?

    /** the setup screen's spinner line (StatusBlock): sending, else looking, else none. "Looking..." only until a
     *  board is found: one setup at a time (user 2026-11-08: "once Feeder is found, stop spinner"); the scan goes on
     *  quietly for the found row's live icons */
    private fun updateBusy() = setupStatus.busy(when {
        sending -> getString(R.string.busy_sending)
        // a Feeder on the cable from the plug until its ID answers (user 2026-12-04: a spinner while detecting it),
        // also with Bluetooth off (no scan): the cable never needs it
        usbReading() -> getString(R.string.usb_reading)
        scanning && devices.checkedRadioButtonId == -1 -> getString(R.string.looking)
        else -> null
    })

    /** a Feeder on the cable whose ID has not answered yet (and may still: under USB_ID_TRIES), on the setup screen */
    private fun usbReading() = !onStatus && ::usbLink.isInitialized && usbLink.up && usbId.isEmpty() &&
        usbIdTries < USB_ID_TRIES

    /** the found boards' rows gone: the pick cleared first (RadioGroup keeps the checked ID of a removed row, so the
     *  "Looking" spinner never came back after a setup and Pair said "Pick your board", 2026-12-04) */
    private fun clearList() {
        devices.clearCheck()
        devices.removeAllViews()
        updateBusy()
    }

    /** the step a finding problem belongs to: 2 (Find it) with a board listed or on the cable, else still 1 (nothing
     *  plugged or found: step 1 must not show its tick, 2026-12-04) */
    private fun findStep() = if (devices.childCount > 0 || (::usbLink.isInitialized && usbLink.up)) STEP_FIND else STEP_PLUG

    /** the setup screen goes on looking after a send that failed */
    private fun keepLooking() {
        if (!onStatus && !scanning && permissionsGranted() && adapter?.isEnabled == true)
            startScan()
    }

    // ---------------- the status screen ----------------

    /** the Feeders set up from this phone and their presence (the server's list, refreshed every 10 s); no Bluetooth
     *  or cable search here (user 2026-11-07): a Feeder plugged in opens the setup screen (plugReceiver) */
    private fun showStatus() {
        onStatus = true
        Log.i(TAG, "screen status")      // test106
        stopScan()
        stopUsb()
        closeSchedule()
        closeHistory()
        changeFor = ""
        resetup = ""
        setupPanel.visibility = View.GONE
        statusPanel.visibility = View.VISIBLE
        findViewById<TextView>(R.id.screen_title).setText(R.string.mine_title)
        shown = ""                      // back on the list: drawn again
        shownRows = ""
        if (!loaded)                    // no list yet (a fresh start): a spinner, never the setup for a list not read
            mainStatus.busy(getString(R.string.busy_server))
        render()
        ticker.removeCallbacksAndMessages(null)
        tick()
    }

    private fun tick() {
        if (!onStatus)
            return
        refreshPresence()
        ticker.postDelayed({ tick() }, TICK_MS / timeScale)
    }

    /** the status list: this phone's Feeders as the server sees them, one radio each (presence, network, battery
     *  icons); the action row acts on the picked one: Feed now, Schedule; History, Change Wi-Fi and Delete in the
     *  three dots */
    private fun render() {
        val k = known()
        val all = rows.filter { k.has(it.first) }
        if (all.none { it.first == selected })
            selected = all.firstOrNull()?.first.orEmpty()
        // every presence refresh lands here: the views are rebuilt only for a change, a rebuild under a finger lost
        // the tap (test110's Delete, 2026-11-01)
        val now = all.joinToString("|") {
            "${it.first},${it.third},${online[it.first]},${batteryMv[it.first]},${charging[it.first]},${ssids[it.first]},${pend[it.first]},${alarms[it.first]}," +
            "${offlineSince[it.first]},${missedFeeds[it.first]},${batteryLow[it.first]}"
        } + "|$selected|${getSystemService(android.app.NotificationManager::class.java).areNotificationsEnabled()}" +
            "|$loaded,${fails >= FAILS_SHOWN}"
        if (now == shown)
            return
        shown = now
        // the rows themselves (radio, name, icons) only for a change of theirs: the presence line's text changes with
        // every minute of "Last check-in", which is the status below, not a row (tests/test109, 2026-12-02)
        val rowsNow = all.joinToString("|") {
            "${it.first},${online[it.first]},${batteryMv[it.first]},${charging[it.first]},${ssids[it.first]},${alarms[it.first]}," +
            "${offlineSince[it.first]},${missedFeeds[it.first]},${batteryLow[it.first]},${devState[it.first]}"
        } + "|$selected"
        val rebuild = rowsNow != shownRows
        shownRows = rowsNow
        if (rebuild)
            mineList.removeAllViews()
        for ((id, _, _) in if (rebuild) all else emptyList())
            mineList.addView(LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = android.view.Gravity.CENTER_VERTICAL    // the name and the icons on one line
                val up = online[id] == true
                addView(RadioButton(context).apply {
                    // its serial (the device ID, as on the USB serial number, in its BLE advertisement and on the server) and its network (user:
                    // minimum text, no shared prefix); the state is in the icons; red: not online
                    text = deviceText(id)
                    if (!up)
                        setTextColor(0xFFC62828.toInt())
                    isChecked = id == selected
                    contentDescription = "pick $id"
                    setOnClickListener { selected = id; render() }
                }, LinearLayout.LayoutParams(-2, -2))     // the icons right after the name, not at the far end
                val pct = batteryMv[id]?.let { BatteryIcon.percent(it) }
                Log.i(TAG, "row $id wifi ${if (up) 1 else 0} red ${if (up) 0 else 1}" +
                      " bat ${pct ?: -1} chg ${if (onUsbPower(id, null)) 1 else 0} name ${deviceText(id)}")   // the tests read the rows
                val gap = (6 * resources.displayMetrics.density).toInt()   // the icons a little apart from the name
                for (icon in rowIcons(id, null))
                    addView(android.widget.ImageView(context).apply {
                        setPaddingRelative(gap, 0, 0, 0)
                        setImageDrawable(icon.drawable)
                        contentDescription = icon.what
                        tooltipText = icon.tip
                    })
            })
        // the last action's answer for a minute, then always the picked board's presence with its next check-in
        // (user 2026-11-07: "always include next checkin time in status")
        val status = android.text.SpannableStringBuilder(listOfNotNull(
            note?.takeIf { it.first == selected && SystemClock.elapsedRealtime() < it.third }?.second,
            all.firstOrNull { it.first == selected }?.third,
            // a fresh start whose list is not read yet: said under the spinner once it keeps failing
            getString(R.string.mine_unknown).takeIf { !loaded && fails >= FAILS_SHOWN }).joinToString("\n"))
        // notifications off: always said here, with the way to turn them on (user 2026-11-08): without them a
        // failed feeding reaches no one
        if (!getSystemService(android.app.NotificationManager::class.java).areNotificationsEnabled()) {
            val link = getString(R.string.notify_turn_on)
            status.append("\n\n").append(getString(R.string.notify_off)).append(" ").append(link)
            status.setSpan(object : android.text.style.ClickableSpan() {
                override fun onClick(v: View) {
                    Log.i(TAG, "notification settings opened")
                    startActivity(Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS)
                        .putExtra(android.provider.Settings.EXTRA_APP_PACKAGE, packageName))
                }
            }, status.length - link.length, status.length, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
            mainStatus.error(true)
        } else
            mainStatus.error(false)
        mainStatus.text.text = status
        mainStatus.text.movementMethod = android.text.method.LinkMovementMethod.getInstance()
        drawAlarm()
        // one asked feeding waits at most (the server keeps one): off until the board took it
        // off for a feeder that cannot take it: switched itself off for its battery, or not present at the server (user
        // 2026-11-27: "feed now should be disabled if feeder self-shutdown and not presence")
        // (the server's "feed" action says so: not switched off, present, no feeding ordered or in progress)
        feedNowButton.isEnabled = selected.isNotEmpty() && !feedSending &&
            (may(selected, "feed") ?: (!feedWaits(selected) && online[selected] == true && problemOf(selected) != "shutdown"))
        scheduleButton.isEnabled = selected.isNotEmpty()
        // what waits for its check-ins, in the server's order (user 2026-11-07): one Wi-Fi change and one asked
        // feeding at most
        val waits = pend[selected] ?: org.json.JSONArray()
        pendingList.visibility = if (waits.length() == 0) View.GONE else View.VISIBLE
        pendingList.text = (listOf(getString(R.string.pending_title, checkinAt(nextAt[selected] ?: 0))) +
            (0 until waits.length()).map { n ->
                val w = waits.getJSONObject(n)
                val what = when (w.getString("kind")) {
                    "wifi" -> getString(if (w.optString("state") == "sent") R.string.pending_wifi_sent else R.string.pending_wifi,
                                        w.optString("ssid"))
                    "feed" -> getString(R.string.pending_feed)
                    else -> w.getString("kind")
                }
                getString(R.string.pending_item, n + 1, what, android.text.format.DateUtils.formatDateTime(this,
                    w.optLong("asked") * 1000, android.text.format.DateUtils.FORMAT_SHOW_TIME))
            }).joinToString("\n")
    }

    /** the setup screen (user 2026-11-07): it keeps looking over Bluetooth and on the cable at once, a spinner under
     *  the list (id null); or the Change Wi-Fi screen of one of mine (id): only the network, sent through the server
     *  for its next check-in (DESIGN.md 8.2), no search (user 2026-11-07) */
    private fun openSetup(id: String?) {
        onStatus = false
        ticker.removeCallbacksAndMessages(null)
        closeSchedule()
        closeHistory()
        statusPanel.visibility = View.GONE
        setupPanel.visibility = View.VISIBLE
        anywayOffered = false
        held = false                       // an earlier send's result is not on this new screen (it kept the next
        heldFor = ""                       // cable board's pick from showing its help, 2026-12-04)
        setupMenu()
        changeFor = id.orEmpty()
        Log.i(TAG, if (changeOnly) "screen change $changeFor" else "screen setup")   // test106
        findViewById<TextView>(R.id.screen_title).setText(if (changeOnly) R.string.change_title else R.string.setup_title)
        for (v in listOf<View>(findViewById(R.id.intro), steps[0], steps[1], steps[2], steps[3], devices))
            v.visibility = if (changeOnly) View.GONE else View.VISIBLE
        sendButton.setText(if (changeOnly) R.string.send_change else R.string.send)
        found.clear()                      // listed again by this screen's own search
        clearList()
        ssidField.setText(ssids[changeFor].orEmpty())   // the network it is on now (not secret); the passphrase hidden
        passwordField.text.clear()
        sendButton.isEnabled = true
        wifiHelp()
        if (changeOnly) {
            stopScan()
            stopUsb()
            return
        }
        startUsb()
        if (usbId.isNotEmpty())
            addUsbRadio()
        // no Find button: the list fills by itself (user 2026-11-07); ready() asks for what is missing first. A
        // running scan goes on: Android ignores an app that starts more than 5 scans in 30 s (test110)
        if (!scanning && ready())
            startScan()
    }

    /** the cable watched while the setup screen is open; the status screen only hears a plug (plugReceiver) */
    private fun startUsb() {
        if (usbOn)
            return
        usbOn = true
        usbLink.start()
        Log.i(TAG, "usb watch on")   // test106: only on the setup screen
    }

    private fun stopUsb() {
        usbTimer.removeCallbacksAndMessages(null)
        if (!usbOn)
            return
        usbOn = false
        usbLink.stop()
        Log.i(TAG, "usb watch off")
    }

    /** a Feeder plugged in while the status screen is open: straight to the setup screen (user 2026-11-07) */
    private val plugReceiver = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            @Suppress("DEPRECATION")
            val d = i.getParcelableExtra<android.hardware.usb.UsbDevice>(UsbManager.EXTRA_DEVICE)
            if (onStatus && d != null && d.vendorId == UsbLink.VID && d.productId == UsbLink.PID) {
                Log.i(TAG, "usb plug: setup")   // test104
                openSetup(null)
            }
        }
    }

    /** debug builds: a simulated Feeder on the cable (FakeBoard.kt), as a real plug: from Feeders straight to Setup.
     *  `adb shell am broadcast -a com.feeder.setup.TEST_PLUG -p com.feeder.setup [--es id <12 hex>]
     *  [--es fail wrong_password|not_found|no_address|no_internet|no_api]`, `TEST_UNPLUG` */
    private val testPlug = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            if (i.action == TEST_UNPLUG)
                return usbLink.close()
            Log.i(TAG, "usb plug: simulated")
            if (onStatus || scheduleFor.isNotEmpty() || historyFor.isNotEmpty())
                openSetup(null)
            usbLink.fakePlug(i.getStringExtra("id") ?: "02AB12CD34EF", i.getStringExtra("fail"))
        }
    }

    /** the Change Wi-Fi screen's send: to the server (PUT /v1/devices/<id>/wifi), handed over at its next
     *  check-in; the board tests it before it keeps it, else keeps its old network (DESIGN.md 8.2). Done at once */
    private fun sendViaServer(id: String, ssid: String, psk: String) {
        sendButton.isEnabled = false
        setupStatus.busy(getString(R.string.busy_sending))
        show(STEP_SAVE, R.string.help_server_sending, id)
        Thread {
            val (code, at) = try {
                val c = Api.open("/v1/devices/$id/wifi")
                c.requestMethod = "PUT"
                c.doOutput = true
                c.connectTimeout = 5000
                c.readTimeout = 5000
                c.setRequestProperty("Content-Type", "application/json")
                c.outputStream.use { it.write(JSONObject().put("ssid", ssid).put("psk", psk).toString().toByteArray()) }
                val code = c.responseCode
                val at = if (code == 200) JSONObject(c.inputStream.bufferedReader().readText()).optLong("at", 0) else 0L
                c.disconnect()
                code to at
            } catch (e: Exception) {
                -1 to 0L
            }
            runOnUiThread {
                Log.i(TAG, "wifi via server $id answer $code")   // test118
                sendButton.isEnabled = true
                setupStatus.busy(null)
                if (code != 200)
                    return@runOnUiThread problem(STEP_SAVE, R.string.err_wifi_server, id)
                note = Triple(id, getString(R.string.wifi_pending, id, ssid, checkinAt(at)), SystemClock.elapsedRealtime() + 60_000L)
                showStatus()
            }
        }.start()
    }

    // ---------------- steps 3 and 4: Wi-Fi, pair and save ----------------

    private fun send(check: Boolean) {
        val address = pickedTag()
        val ssid = ssidField.text.toString().toByteArray(Charsets.UTF_8)
        val psk = passwordField.text.toString().toByteArray(Charsets.UTF_8)
        // the board first, then the fields: with nothing found the screen stays at step 1 (a field error jumped to
        // step 3 and ticked 1 and 2, 2026-12-04)
        if (!changeOnly && devices.childCount == 0)   // no list to pick from: nothing found yet, still step 1
            return problem(STEP_PLUG, R.string.help_none_found)
        if (!changeOnly && (address == null || (address != USB_TAG && !found.containsKey(address))))
            return problem(findStep(), R.string.err_pick)
        if (ssid.isEmpty() || ssid.size > 32)
            return problem(STEP_WIFI, R.string.err_ssid)
        if (psk.size > 63)
            return problem(STEP_WIFI, R.string.err_password)
        // the dots stand for the stored password, which the app cannot send back: the same network needs it typed
        if (changeOnly && psk.isEmpty() && ssids[changeFor] == ssidField.text.toString())
            return problem(STEP_WIFI, R.string.err_password_retype)
        if (changeOnly)                      // one of mine: at its next check-in
            return sendViaServer(changeFor, ssidField.text.toString(), passwordField.text.toString())
        address ?: return problem(findStep(), R.string.err_pick)   // checked above: smart cast for what follows
        if (address == USB_TAG)
            return sendUsb(check, ssid, psk)
        val (device, name) = found.getValue(address)
        stopScan()
        /* the board keeps no pairings (DESIGN.md 3.4): a bond from an earlier setup is stale, every send pairs anew */
        if (device.bondState != BluetoothDevice.BOND_NONE && !removeBond(device))
            return problem(STEP_SAVE, R.string.err_unpair, name)
        boardName = name
        heldFor = address
        boardId = ids[address] ?: ""
        ssidText = ssidField.text.toString()
        checked = check
        committed = false
        held = false
        val commit = if (check) COMMIT_CHECK else COMMIT_UNCHECKED
        attempt = (1..Int.MAX_VALUE).random()
        val id = ByteArray(4) { (attempt shr (8 * it)).toByte() }
        /* an open network writes no passphrase: the board starts each connection empty and its BLE stack refuses
         * zero-length writes (tests/test040) */
        planned = listOfNotNull(SSID to ssid, if (psk.isNotEmpty()) PSK to psk else null,
            COMMIT to byteArrayOf(commit) + id)
        writes = ArrayDeque(planned)
        this.device = device
        sending = true
        updateBusy()
        tries = 1
        reconciling = false
        watchAdapter()
        sendButton.isEnabled = false
        anywayOffered = false
        setupMenu()
        show(STEP_SAVE, R.string.help_connecting, name)
        armTimeout()
        fetchPin {
            watchPairingRequest()
            connectWhenUnpaired(device, SystemClock.elapsedRealtime() + UNPAIR_MS)
        }
    }

    /** the board's pairing PIN from the server (GET /v1/devices/<id>/pin): the app holds no secret; then [then] (the
     *  BLE connect, or the USB lines). No server, no setup: the board refuses a pairing or a cable setup without it */
    private fun fetchPin(then: () -> Unit) {
        val id = boardId
        pinAdded = ""
        Thread {
            val got = try {
                if (id.isEmpty()) throw IllegalStateException("no device ID advertised")
                val c = Api.open("/v1/devices/$id/pin?phone=$phoneId")
                c.connectTimeout = 3000
                c.readTimeout = 3000
                val j = JSONObject(c.inputStream.bufferedReader().use { it.readText() })
                c.disconnect()
                j.getString("pin").takeIf { it.length == 6 && it.all(Char::isDigit) } ?: ""
            } catch (e: Exception) {
                ""
            }
            runOnUiThread {
                if (!sending)
                    return@runOnUiThread
                if (got.isEmpty())
                    return@runOnUiThread fail(R.string.err_no_pin, boardName)
                pin = got
                pinAdded = if (known().has(id)) "" else id
                then()
            }
        }.start()
    }

    /** Android asks for the passkey (LE passkey entry comes as PAIRING_VARIANT_PIN): the app enters it itself, and the
     *  user sees no PIN prompt */
    private fun watchPairingRequest() {
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context, intent: Intent) {
                @Suppress("DEPRECATION")
                val d = intent.getParcelableExtra<BluetoothDevice>(BluetoothDevice.EXTRA_DEVICE) ?: return
                if (d.address != device?.address || pin.isEmpty() ||
                    intent.getIntExtra(BluetoothDevice.EXTRA_PAIRING_VARIANT, -1) != BluetoothDevice.PAIRING_VARIANT_PIN)
                    return
                if (!d.setPin(pin.toByteArray())) {
                    Log.w(TAG, "pairing PIN not accepted by the phone")   // the system dialog stays: the user types it
                    return
                }
                // answered: the system's PIN dialog is not needed. The request is an ordered broadcast and this
                // receiver runs before Settings (priority): stopping it keeps the dialog away (it flashed for ~2 s)
                if (isOrderedBroadcast)
                    abortBroadcast()
                Log.i(TAG, "pairing PIN entered by the app")
            }
        }
        pinReceiver = receiver
        val filter = IntentFilter(BluetoothDevice.ACTION_PAIRING_REQUEST).apply { priority = IntentFilter.SYSTEM_HIGH_PRIORITY - 1 }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
            registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED)   // the Bluetooth app's broadcast (cf. bond)
        else
            registerReceiver(receiver, filter)
    }

    private fun removeBond(d: BluetoothDevice) = try {
        d.javaClass.getMethod("removeBond").invoke(d) as Boolean    // no public API; test040's BleOp uses it too
    } catch (e: ReflectiveOperationException) {
        false
    }

    private fun connectWhenUnpaired(device: BluetoothDevice, until: Long) {
        when {
            device.bondState == BluetoothDevice.BOND_NONE -> connect()
            SystemClock.elapsedRealtime() > until -> {
                finishSend(null)
                problem(STEP_SAVE, R.string.err_unpair, boardName)
            }
            else -> main.postDelayed({ connectWhenUnpaired(device, until) }, 100)
        }
    }

    private val timeout = Runnable { fail(R.string.err_timeout) }

    private fun armTimeout() {
        main.removeCallbacks(timeout)
        main.postDelayed(timeout, SEND_TIMEOUT_MS)
    }

    /** the next STATUS read; each answer schedules the one after it (one GATT request at a time) */
    private val poll = Runnable {
        val g = gatt ?: return@Runnable
        val c = g.getService(SERVICE)?.getCharacteristic(STATUS) ?: return@Runnable
        if (!g.readCharacteristic(c))
            schedulePoll()               // the stack was busy: try again
    }

    private fun schedulePoll() {
        main.removeCallbacks(poll)
        main.postDelayed(poll, POLL_MS)
    }

    /** closes the connection and turns the buttons back on; then [done], if a send was running */
    private fun finishSend(done: (() -> Unit)?) {
        main.removeCallbacksAndMessages(null)
        bondReceiver?.let { unregisterReceiver(it) }
        pinReceiver?.let { unregisterReceiver(it) }
        pinReceiver = null
        pin = ""
        bondReceiver = null
        adapterReceiver?.let { unregisterReceiver(it) }
        adapterReceiver = null
        closeGatt()
        val wasSending = sending
        sending = false
        updateBusy()
        reconciling = false
        viaUsb = false
        usbAwait = null
        usbSteps.clear()
        usbLater.clear()
        usbSwitching = false
        sendButton.isEnabled = true
        if (wasSending) {
            held = true                  // its result stays until the next pick or send
            done?.invoke()
        }
    }

    private fun fail(res: Int, vararg args: Any) {
        // not when the board may have stored the network (the link lost after the commit): it finishes the check alone
        if (res != R.string.err_unconfirmed && res != R.string.err_usb_unconfirmed)
            takeBack()
        finishSend { problem(STEP_SAVE, res, *args); keepLooking() }
    }

    /** the PIN's fetch made this phone the board's user; a setup that failed takes that back, or the board (one of mine
     *  now) would leave Setup and the retry after a wrong password had no row (test104, 2026-11-08). Every send fetches
     *  the PIN again, Save without checking too */
    private fun takeBack() {
        val id = pinAdded
        pinAdded = ""
        if (id.isNotEmpty())
            Thread {
                try {
                    val c = Api.open("/v1/devices/$id")     // a new board: nobody else had it on the list
                    c.requestMethod = "DELETE"
                    c.connectTimeout = 3000
                    c.readTimeout = 3000
                    Log.i(TAG, "setup failed: $id not added (${c.responseCode})")
                    c.disconnect()
                } catch (e: Exception) {
                    Log.w(TAG, "setup failed: $id still on the list ($e)")
                }
            }.start()
    }

    private fun closeGatt() {
        gatt?.let {
            if (permissionsGranted()) {
                it.disconnect()
                it.close()
            }
        }
        gatt = null
    }

    private fun connect() {
        val d = device ?: return
        discovered = false
        gatt = d.connectGatt(this, false, gattCallback, BluetoothDevice.TRANSPORT_LE)
        // the phone starts the pairing with every connect, retries too: with it pending the board's Security Request
        // asks the app for the PIN (no dialog: Samsung asks once, 2.3 -> 1.2 s, test102); without it Samsung shows its
        // "Pair" dialog first. A connect that timed out (status 133, the phone's 5 s) ended the pending one with it,
        // and the retry got that dialog (test102, 2026-11-02)
        if (d.bondState == BluetoothDevice.BOND_NONE)
            d.createBond()
    }

    private fun connectTries() =
        if (device?.address?.let { usbPower[it] } == true) CONNECT_TRIES else CONNECT_TRIES_BATTERY

    /** a connect that failed or dropped before the commit: nothing reached the board, connect again */
    private fun retryConnect() {
        closeGatt()
        tries++
        writes = ArrayDeque(planned)
        main.postDelayed({ if (sending && gatt == null) connect() }, RETRY_MS)
    }

    /** the board stored the network: Done, then the Feeders screen with it picked */
    private fun saved() = finishSend {
        remember()
        // a checked save ends with the board's check-in (the check's API step is its poll, provision.c): the server has
        // its whole status now, loadMine() below shows it at once (user 2026-12-04)
        found.clear()
        clearList()
        show(STEP_DONE, if (checked) R.string.help_done else R.string.help_done_unchecked, boardName, ssidText)
        // Done -> the Feeders screen at once, the board picked, the answer in its status (user 2026-11-08:
        // "once done we need to go to status screen automatically")
        if (boardId.isNotEmpty())
            selected = boardId           // no "Done. Joined" note: the status keeps its one format (user 2026-12-04)
        showStatus()
        loadMine()
        if (boardId.isNotEmpty())
            defaultSchedule(boardId)
        alertPermissions()
    }

    private val reconcileDeadline = Runnable { fail(R.string.err_unconfirmed, boardName) }

    /** the link (or Bluetooth) lost after the commit: the board may have stored the network; reconnect and read STATUS
     *  for this attempt instead of guessing */
    private fun lostAfterCommit() {
        closeGatt()
        main.removeCallbacks(timeout)
        main.removeCallbacks(poll)
        if (!reconciling) {
            reconciling = true
            main.postDelayed(reconcileDeadline, RECONCILE_MS)
            serverCheck()
        }
        firstRead = true
        writes = ArrayDeque()
        if (adapter?.isEnabled != true)
            return show(STEP_SAVE, R.string.help_bluetooth_off_reconnect, boardName)
        show(STEP_SAVE, R.string.help_reconnecting, boardName)
        main.postDelayed({ if (sending && gatt == null) connect() }, RETRY_MS)
    }

    /** while reconnecting after a lost link: the board that finished its check alone goes to the main firmware and
     *  stops advertising for setup, so the reconnect cannot find it; its check-in at the server on the network just
     *  sent, newer than the commit, is the answer (test105 2026-11-09: the app said "plug it in" for a stored network) */
    private fun serverCheck() {
        val id = boardId
        val ssid = ssidText
        if (id.isEmpty())
            return
        Thread {
            while (true) {
                if (!(reconciling && sending))   // read off the main thread: a stale read costs one more poll
                    return@Thread
                try {
                    val c = Api.open("/v1/devices/$id")
                    c.connectTimeout = 3000
                    c.readTimeout = 3000
                    val j = if (c.responseCode == 200) JSONObject(c.inputStream.bufferedReader().readText()) else null
                    c.disconnect()
                    val since = (SystemClock.elapsedRealtime() - commitAt) / 1000
                    if (j != null && j.optBoolean("online") && j.optString("ssid") == ssid &&
                        j.optLong("last_seen_s", Long.MAX_VALUE) < since) {
                        main.post {
                            if (reconciling && sending) {
                                Log.i(TAG, "lost link: $id checked in on the new network: saved")
                                reconciling = false
                                main.removeCallbacks(reconcileDeadline)
                                saved()
                            }
                        }
                        return@Thread
                    }
                } catch (e: Exception) {
                    Log.w(TAG, "lost link: server check ($e)")
                }
                SystemClock.sleep(1500)
            }
        }.start()
    }

    /** Bluetooth turned off during a send gives no disconnect callback (test105): watch the adapter itself */
    private fun watchAdapter() {
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context, intent: Intent) {
                when (intent.getIntExtra(BluetoothAdapter.EXTRA_STATE, BluetoothAdapter.ERROR)) {
                    BluetoothAdapter.STATE_TURNING_OFF, BluetoothAdapter.STATE_OFF ->
                        if (committed) lostAfterCommit() else fail(R.string.err_bluetooth_off)
                    BluetoothAdapter.STATE_ON -> if (reconciling && gatt == null) lostAfterCommit()
                }
            }
        }
        adapterReceiver = receiver
        registerReceiver(receiver, IntentFilter(BluetoothAdapter.ACTION_STATE_CHANGED))
    }

    /** a pairing that did not complete: declined, or the board on battery */
    private fun pairingFailed() = fail(R.string.err_pairing_refused)

    private val gattCallback = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, st: Int, newState: Int) {
            main.post {
                if (g != gatt) return@post
                if (newState == BluetoothProfile.STATE_CONNECTED) {
                    // short connection interval for the few seconds of setup: at the phone's 45 ms the discovery,
                    // the writes and each check step's notification waited on it (test102)
                    g.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH)
                    if (!g.requestMtu(MTU))
                        pairThenDiscover(g)
                } else if (newState == BluetoothProfile.STATE_DISCONNECTED) {
                    when {
                        committed -> lostAfterCommit()
                        bondReceiver != null -> pairingFailed()                  // dropped while pairing
                        tries < connectTries() -> retryConnect()
                        else -> fail(R.string.err_disconnected, st)
                    }
                }
            }
        }

        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, st: Int) {
            main.post { if (g == gatt) pairThenDiscover(g) }
        }

        override fun onServicesDiscovered(g: BluetoothGatt, st: Int) {
            main.post {
                if (g != gatt) return@post
                discovered = true
                startWrites(g)
            }
        }

        override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, st: Int) {
            main.post {
                if (g != gatt) return@post
                when (st) {
                    BluetoothGatt.GATT_SUCCESS -> writeNext(g)
                    BluetoothGatt.GATT_INSUFFICIENT_AUTHENTICATION, BluetoothGatt.GATT_INSUFFICIENT_ENCRYPTION -> pairingFailed()
                    else -> fail(R.string.err_no_service)
                }
            }
        }

        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) {
            main.post { if (g == gatt && c.uuid == STATUS) onStatus(value) }
        }

        @Deprecated("Android 12 and older")
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
            @Suppress("DEPRECATION")
            val value = c.value ?: return
            main.post { if (g == gatt && c.uuid == STATUS) onStatus(value) }
        }

        override fun onCharacteristicRead(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray, st: Int) {
            main.post { if (g == gatt && c.uuid == STATUS) onRead(value, st) }
        }

        @Deprecated("Android 12 and older")
        override fun onCharacteristicRead(g: BluetoothGatt, c: BluetoothGattCharacteristic, st: Int) {
            @Suppress("DEPRECATION")
            val value = c.value ?: ByteArray(0)
            main.post { if (g == gatt && c.uuid == STATUS) onRead(value, st) }
        }

        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, st: Int) {
            main.post {
                if (g != gatt) return@post
                when {
                    st == BluetoothGatt.GATT_SUCCESS -> writeNext(g)
                    st == BluetoothGatt.GATT_INSUFFICIENT_AUTHENTICATION || st == BluetoothGatt.GATT_INSUFFICIENT_ENCRYPTION -> pairingFailed()
                    c.uuid == COMMIT -> lostAfterCommit()     // the board may have taken it: read STATUS for it
                    else -> fail(R.string.err_refused, what(c.uuid), st)
                }
            }
        }
    }

    /** the board asks for encryption on connect: discovery runs meanwhile (it needs none; after the bond it cost
     *  0.4 s, test102), the writes wait for both */
    private fun pairThenDiscover(g: BluetoothGatt) {
        val device = g.device
        discovered = false
        bonded = device.bondState == BluetoothDevice.BOND_BONDED
        g.discoverServices()
        if (bonded) {
            if (!reconciling)
                show(STEP_SAVE, R.string.help_sending)      // paired already while the MTU was asked
            return
        }
        show(STEP_SAVE, R.string.help_pairing, boardName)
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(ctx: Context, intent: Intent) {
                @Suppress("DEPRECATION")
                val d = intent.getParcelableExtra<BluetoothDevice>(BluetoothDevice.EXTRA_DEVICE)
                if (d?.address != device.address || g != gatt) return
                when (intent.getIntExtra(BluetoothDevice.EXTRA_BOND_STATE, BluetoothDevice.BOND_NONE)) {
                    BluetoothDevice.BOND_BONDED -> {
                        unregisterReceiver(this)
                        bondReceiver = null
                        bonded = true
                        if (!reconciling)
                            show(STEP_SAVE, R.string.help_sending)
                        startWrites(g)
                    }
                    BluetoothDevice.BOND_NONE -> pairingFailed()
                }
            }
        }
        bondReceiver = receiver
        val filter = IntentFilter(BluetoothDevice.ACTION_BOND_STATE_CHANGED)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
            /* exported: the bond broadcast comes from the Bluetooth app's uid, and a NOT_EXPORTED receiver never got it
             * (Samsung, Android 13, test102 2026-10-30); only the system may send this protected broadcast */
            registerReceiver(receiver, filter, Context.RECEIVER_EXPORTED)
        else
            registerReceiver(receiver, filter)
        if (device.bondState == BluetoothDevice.BOND_NONE)
            device.createBond()
    }

    private fun startWrites(g: BluetoothGatt) {
        if (!discovered || !bonded)
            return
        if (g.getService(SERVICE) == null) fail(R.string.err_no_service) else subscribe(g)
    }

    /** STATUS notifications on, before anything is written: the check reports through them */
    private fun subscribe(g: BluetoothGatt) {
        val c = g.getService(SERVICE)?.getCharacteristic(STATUS) ?: return fail(R.string.err_no_service)
        val d = c.getDescriptor(CCC) ?: return fail(R.string.err_no_service)
        g.setCharacteristicNotification(c, true)
        val value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
        val started = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            g.writeDescriptor(d, value) == BluetoothStatusCodes.SUCCESS
        } else {
            @Suppress("DEPRECATION")
            d.value = value
            @Suppress("DEPRECATION")
            g.writeDescriptor(d)
        }
        if (!started)
            fail(R.string.err_no_service)
    }

    private fun onRead(v: ByteArray, st: Int) {
        if (st == BluetoothGatt.GATT_SUCCESS)
            onStatus(v)
        if (gatt != null)
            schedulePoll()
    }

    /** the board's check, from a notification or a read alike: progress, then SAVED or a failure (nothing stored) */
    private fun onStatus(v: ByteArray) {
        if (!committed || v.isEmpty()) return
        val state = v[0].toInt() and 0xff
        val detail = if (v.size >= 3) (v[1].toInt() and 0xff) or ((v[2].toInt() and 0xff) shl 8) else 0
        val id = if (v.size >= 7) (3..6).fold(0) { a, i -> a or ((v[i].toInt() and 0xff) shl (8 * (i - 3))) } else 0
        if (id != attempt) {
            if (reconciling && firstRead)        // after a lost link: the board never took this commit, or restarted
                fail(if (id == 0 && state == WIFI_CHK_IDLE) R.string.err_unconfirmed else R.string.err_not_sent, boardName)
            return
        }
        if (reconciling) {                       // reconnected: the board answers for this attempt
            reconciling = false
            main.removeCallbacks(reconcileDeadline)
            lastState = -1
        }
        firstRead = false
        if (state == WIFI_CHK_IDLE || state == lastState) return
        lastState = state
        armTimeout()
        when (state) {
            WIFI_CHK_JOINING -> show(STEP_SAVE, R.string.help_check_join, ssidText)
            WIFI_CHK_ADDRESS -> show(STEP_SAVE, R.string.help_check_address)
            WIFI_CHK_INTERNET -> show(STEP_SAVE, R.string.help_check_internet)
            WIFI_CHK_SAVED -> saved()
            else -> {
                // where the board is now may be the only problem: offer to store unchecked
                val placeOnly = state in setOf(WIFI_CHK_NOT_FOUND, WIFI_CHK_NO_ADDRESS, WIFI_CHK_NO_DNS, WIFI_CHK_NO_INTERNET, WIFI_CHK_CAPTIVE, WIFI_CHK_NO_API)
                takeBack()                // nothing stored: the board stays new
                finishSend {
                    when (state) {
                        WIFI_CHK_NOT_FOUND -> problem(STEP_WIFI, R.string.chk_not_found, ssidText)
                        WIFI_CHK_WRONG_PASSWORD -> problem(STEP_WIFI, R.string.chk_wrong_password, ssidText, detail)
                        WIFI_CHK_JOIN_FAILED -> problem(STEP_SAVE, R.string.chk_join_failed, detail)
                        WIFI_CHK_NO_ADDRESS -> problem(STEP_SAVE, R.string.chk_no_address)
                        WIFI_CHK_NO_DNS -> problem(STEP_SAVE, R.string.chk_no_dns)
                        WIFI_CHK_NO_INTERNET -> problem(STEP_SAVE, R.string.chk_no_internet)
                        WIFI_CHK_CAPTIVE -> problem(STEP_WIFI, R.string.chk_captive, detail)
                        WIFI_CHK_BUSY -> problem(STEP_SAVE, R.string.chk_busy)
                        WIFI_CHK_SAVE_FAILED -> problem(STEP_SAVE, R.string.chk_save_failed)
                        WIFI_CHK_NO_API -> problem(STEP_SAVE, R.string.chk_no_api, detail)
                        else -> problem(STEP_SAVE, R.string.chk_unknown, state)
                    }
                    anywayOffered = placeOnly
                    setupMenu()
                    Log.i(TAG, "anyway offered ${if (placeOnly) 1 else 0}")   // BleOp: the menu item to press
                }
            }
        }
    }

    private fun writeNext(g: BluetoothGatt) {
        val next = writes.removeFirstOrNull()
        if (next == null) {
            if (committed)
                schedulePoll()           // the board reports on STATUS: notified, and read as well
            return
        }

        val (uuid, value) = next
        if (uuid == COMMIT) {
            committed = true             // STATUS may answer before the write does (save, busy)
            commitAt = SystemClock.elapsedRealtime()
            lastState = -1
        }
        val c = g.getService(SERVICE)?.getCharacteristic(uuid) ?: return fail(R.string.err_no_service)
        val started = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            g.writeCharacteristic(c, value, BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT) == BluetoothStatusCodes.SUCCESS
        } else {
            @Suppress("DEPRECATION")
            c.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            @Suppress("DEPRECATION")
            c.value = value
            @Suppress("DEPRECATION")
            g.writeCharacteristic(c)
        }
        if (!started)
            fail(R.string.err_write, what(uuid))
    }

    // ---------------- the USB cable ----------------

    /** the board on the cable as the one picked in the setup list (once): the cable first (DESIGN.md 3.4a), the
     *  list adjusted on the fly; one of mine is not listed (new devices only, user 2026-11-07) */
    private fun addUsbRadio() {
        if (isMine(usbId))
            return
        if (devices.findViewWithTag<View>(USB_TAG) == null)
            devices.addView(RadioButton(this).apply {
                id = View.generateViewId()
                tag = USB_TAG
                text = usbId
                setCompoundDrawablesRelative(null, null, iconStrip(usbId, USB_TAG), null)
            }, 0)
        devices.check(devices.findViewWithTag<View>(USB_TAG).id)
        updateBusy()
    }

    private fun onUsbUp(up: Boolean) {
        usbTimer.removeCallbacksAndMessages(null)
        if (up) {
            usbIdTries = 0
            askId(0)
            updateBusy()                     // the cable's spinner line until the ID answers
            if (!onStatus && !sending)       // not on a setup's own switch and return
                wifiHelp()
            return
        }
        if (sending && viaUsb && usbSwitching) {
            Log.i(TAG, "usb board $usbId switching to its setup firmware")   // test104
            usbId = ""                   // its ID answered again on the way back
            return
        }
        if (sending && viaUsb)
            fail(if (committed) R.string.err_usb_unconfirmed else R.string.err_usb_gone, boardName)
        Log.i(TAG, "usb board ${usbId.ifEmpty { "-" }} gone")
        usbId = ""
        ids.remove(USB_TAG)
        stored.remove(USB_TAG)
        devices.findViewWithTag<View>(USB_TAG)?.let {
            if (it.id == devices.checkedRadioButtonId)
                devices.clearCheck()            // the cable's board gone: looking again
            devices.removeView(it)
        }
        updateBusy()
        if (!onStatus && !sending && step != STEP_DONE && !held)   // Done stays: the board ends the link itself after it
            wifiHelp()
    }

    /** the setup port may answer a moment after the USB device is listed: ask until answered */
    private fun askId(n: Int) {
        usbIdTries = n
        if (usbId.isNotEmpty() || !usbLink.up)
            return                           // answered or gone
        if (n >= USB_ID_TRIES) {             // never answering: the spinner goes, the user is told (no silent wait)
            Log.i(TAG, "usb board silent after $USB_ID_TRIES ID tries")
            updateBusy()
            if (!onStatus && !sending)
                problem(STEP_FIND, R.string.err_usb_silent)
            return
        }
        usbLink.write("ID")
        usbTimer.postDelayed({ askId(n + 1) }, 1_000L)
    }

    /** a line from the board: the ID answer, a STATUS (pushed on every change, also before a command's OK), or the
     *  answer to the command sent last */
    private fun onUsbLine(line: String) {
        val p = line.split(' ')
        when {
            p[0] == "ID" && p.size >= 3 -> {
                if (usbSwitching && sending && viaUsb) {   // back from the switch: the setup firmware's lines now
                    usbId = p[1]
                    if (p.getOrNull(5) == "main")
                        return                       // the switch failed, the main firmware back: the timeout says so
                    usbSwitching = false
                    usbMain = false
                    Log.i(TAG, "usb board $usbId on its setup firmware")   // test104
                    armTimeout()
                    usbSteps = ArrayDeque(listOf("PIN $pin") + usbLater)
                    usbLater.clear()
                    return usbNext()
                }
                if (usbId == p[1])
                    return
                if (p[1] != boardId)
                    held = false                     // another board on the cable: the last one's result goes
                usbId = p[1]
                usbStored = p[2] == "1"
                usbMain = p.getOrNull(5) == "main"   // ID <id> <stored> <mV> <USB power> setup|main (DESIGN.md 3.4a)
                ids[USB_TAG] = usbId
                stored[USB_TAG] = usbStored
                if (p.size >= 5) {                   // ID <id> <stored> <battery mV, -1 none> <USB power>
                    p[3].toIntOrNull()?.takeIf { it >= 0 }?.let { batteryMv[p[1]] = it }
                    charging[p[1]] = p[4] == "1"
                }
                Log.i(TAG, "usb board $usbId creds ${if (usbStored) 1 else 0}")   // test104
                // its row added, picked (the list adjusted on the fly), never over a setup that runs (the board
                // just set up is one of mine now: not listed)
                if (!onStatus && !sending)
                    addUsbRadio()
                updateBusy()                         // the cable's spinner line ends with the answer
                if (!onStatus && !sending && isMine(usbId))
                    wifiHelp()                       // one of mine: no row, the reading help goes
            }
            p[0] == "STATUS" && p.size >= 4 -> {
                if (!sending || !viaUsb)
                    return
                val st = p[1].toIntOrNull() ?: return
                val d = p[2].toIntOrNull() ?: 0
                val a = p[3].toLongOrNull()?.toInt() ?: 0
                onStatus(byteArrayOf(st.toByte(), d.toByte(), (d shr 8).toByte(),
                    a.toByte(), (a shr 8).toByte(), (a shr 16).toByte(), (a shr 24).toByte()))
            }
            sending && viaUsb && usbAwait != null -> {
                val cmd = usbAwait!!
                usbAwait = null
                when (line) {
                    "OK" -> usbNext()
                    "ERR PIN" -> fail(R.string.err_usb_pin, boardName)
                    "ERR LOCKED" -> fail(R.string.err_usb_locked, boardName)
                    else -> fail(R.string.err_usb_refused, boardName, getString(when (cmd) {
                        "SSID" -> R.string.what_ssid
                        "PSK" -> R.string.what_psk
                        "SETUP" -> R.string.what_setup
                        else -> R.string.what_commit
                    }), line)
                }
            }
        }
    }

    /** the same check as over BLE, in lines: PIN, SSID, PSK (none for an open network), COMMIT; then STATUS reports.
     *  On the main firmware (a set-up board, DESIGN.md 3.4a): PIN, SETUP, the switch, then those lines */
    private fun sendUsb(check: Boolean, ssid: ByteArray, psk: ByteArray) {
        if (!usbLink.up || usbId.isEmpty())
            return problem(STEP_PLUG, R.string.err_usb_gone, usbId)
        stopScan()
        boardName = usbId
        heldFor = USB_TAG
        boardId = usbId
        ssidText = ssidField.text.toString()
        checked = check
        committed = false
        attempt = (1..Int.MAX_VALUE).random()
        viaUsb = true
        sending = true
        updateBusy()
        sendButton.isEnabled = false
        anywayOffered = false
        setupMenu()
        show(STEP_SAVE, R.string.help_usb_sending, boardName)
        armTimeout()
        val hex = { b: ByteArray -> b.joinToString("") { "%02x".format(it) } }
        val lines = listOfNotNull("SSID ${hex(ssid)}", if (psk.isNotEmpty()) "PSK ${hex(psk)}" else null,
            "COMMIT ${if (check) 1 else 2} $attempt")
        fetchPin {
            usbSteps = ArrayDeque(listOf("PIN $pin") + if (usbMain) listOf("SETUP") else lines)
            usbLater = ArrayDeque(if (usbMain) lines else listOf())
            usbNext()
        }
    }

    private fun usbNext() {
        val l = usbSteps.removeFirstOrNull() ?: return
        val cmd = l.substringBefore(' ')
        if (cmd == "COMMIT") {
            committed = true             // its first STATUS comes before its OK
            lastState = -1
        }
        if (cmd == "SETUP") {
            usbSwitching = true          // its OK, then the link goes: not a pull
            armTimeout()
        }
        usbAwait = cmd
        if (!usbLink.write(l))
            fail(R.string.err_usb_gone, boardName)
    }

    // ---------------- the Feeders set up from this phone ----------------

    private fun known() = mine

    /** one of mine as the setup list sees it: never listed (new boards only), but the offline one whose card's Set up
     *  again opened the setup */
    private fun isMine(id: String) = known().has(id) && id != resetup

    private var refusedShown = false

    /** the server does not know this phone's key (server/auth.go): its code said once, to send to the owner, who adds
     *  it to the server's list; asked again at the next refusal after the dialog is closed */
    private fun notAllowed() {
        if (refusedShown)
            return
        refusedShown = true
        android.app.AlertDialog.Builder(this)
            .setTitle(R.string.not_allowed_title)
            .setMessage(getString(R.string.not_allowed_text, PhoneKey.code))
            .setPositiveButton(R.string.not_allowed_send) { _, _ ->
                startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain")
                    .putExtra(Intent.EXTRA_TEXT, getString(R.string.not_allowed_message, PhoneKey.code)), null))
            }
            .setNegativeButton(android.R.string.ok, null)
            .setOnDismissListener { refusedShown = false }
            .show()
    }

    /** every board on the server (GET /v1/devices; each allowed phone sees them all): the list and each one's presence and
     *  network. No server: the list unchanged, asked again after 1 s, said so per row from the third failed read in a
     *  row on (then every 3 s while the app is in front) */
    private fun loadMine() {
        val seq = ++loadSeq
        Thread {
            val list = try {
                val c = Api.open("/v1/devices")
                c.connectTimeout = 3000
                c.readTimeout = 3000
                if (c.responseCode == 401 || c.responseCode == 403)   // this phone not on the server's list (auth.go)
                    runOnUiThread { notAllowed() }
                val a = org.json.JSONArray(c.inputStream.bufferedReader().use { it.readText() })
                c.disconnect()
                (0 until a.length()).map { a.getJSONObject(it) }
            } catch (e: Exception) {
                null
            }
            runOnUiThread {
                if (seq != loadSeq)                  // a newer read is out: its answer counts
                    return@runOnUiThread
                if (list == null) {
                    // one read lost (the phone just woken, a network change) is no news: the rows stay as last read
                    // and it is asked again at once; "Status unknown" only when it keeps failing, and the setup
                    // never opens for a list that was not read (it did after a restart without a network: the
                    // Feeders were gone, 2026-12-08)
                    fails++
                    Log.i(TAG, "mine not read ($fails)")
                    if (onStatus && (front || fails < FAILS_SHOWN)) {
                        ticker.removeCallbacksAndMessages(null)
                        ticker.postDelayed({ tick() }, if (fails < FAILS_SHOWN) RETRY_FIRST_MS else RETRY_LATER_MS)
                    }
                    if (fails < FAILS_SHOWN)
                        return@runOnUiThread
                } else {
                    fails = 0
                    if (!loaded) {
                        loaded = true
                        mainStatus.busy(null)
                    }
                }
                if (list != null) {
                    mine = JSONObject().apply { for (j in list) put(j.getString("id"), JSONObject()) }
                    for (j in list) {
                        online[j.getString("id")] = j.getBoolean("online")
                        j.optInt("battery_mv", -1).takeIf { it >= 0 }?.let { batteryMv[j.getString("id")] = it }
                        if (j.has("charging"))
                            charging[j.getString("id")] = j.getBoolean("charging")
                        j.optString("ssid").takeIf { it.isNotEmpty() }?.let { ssids[j.getString("id")] = it }
                        nextAt[j.getString("id")] = j.optLong("next_checkin", 0)
                        pend[j.getString("id")] = j.optJSONArray("pending") ?: org.json.JSONArray()
                        // the server's open failed-feeding alarm (reason, when the feeding ran), none: absent
                        j.optJSONObject("alarm")?.takeIf { it.optBoolean("open") }
                            ?.let { alarms[j.getString("id")] = it.optString("reason") to it.optLong("since") }
                            ?: alarms.remove(j.getString("id"))
                        offlineSince[j.getString("id")] = j.optLong("offline_since", 0)
                        missedFeeds[j.getString("id")] = j.optInt("missed_feeds", 0)
                        batteryLow[j.getString("id")] = j.optBoolean("battery_low")
                        val id = j.getString("id")
                        if (j.has("state")) {
                            devState[id] = j.getString("state")
                            devActions[id] = j.optJSONArray("actions")?.let { a -> (0 until a.length()).map { a.getString(it) }.toSet() } ?: emptySet()
                            // the notifications follow the state too: one whose cause is over at the server goes,
                            // whoever ended it (another phone, the feeder's next OK feeding, the charger)
                            val nm = getSystemService(android.app.NotificationManager::class.java)
                            if (devState[id] !in setOf("stuck", "short", "empty", "shutdown") && alarms[id] == null)
                                FeedAlarm.acknowledge(this, id)
                            if (devState[id] != "battery_low")
                                nm.cancel(("battery$id").hashCode())
                            // only the "is offline" notice: "is back online" shares its place and stays until read
                            if (devState[id] != "offline" && nm.activeNotifications.any {
                                    it.id == ("presence$id").hashCode() && it.notification.extras.getBoolean(PushService.EXTRA_OFFLINE) })
                                nm.cancel(("presence$id").hashCode())
                        } else {
                            devState.remove(id)
                            devActions.remove(id)
                        }
                    }
                }
                rows = (list?.map { j -> Triple(j.getString("id"), j.getString("id"), line(j)) }
                        ?: mine.keys().asSequence().map { Triple(it, it, getString(R.string.mine_unknown)) }.toList())
                for (r in rows)
                    Log.i(TAG, "mine ${r.first}: ${r.third}")
                // an empty status list is no screen: straight to the setup (user 2026-11-07); only one the server gave
                if (onStatus && list != null && mine.length() == 0)
                    openSetup(null)
                else if (onStatus)
                    render()
            }
        }.start()
    }

    /** "small" / "big" from a feed record's servings (1 = one cycle, 2 = big, DESIGN.md 11) */
    private fun portionName(f: JSONObject): String =
        getString(if (f.optInt("servings", 1) >= 2) R.string.portion_big_word else R.string.portion_small_word)

    /** ", 1 top-up" / ", no top-ups" from a feed record's topups (user 2026-12-06: "also report how many topups was
     *  done", "this is more important than over"); "" for a report from a board before it */
    private fun topupsText(f: JSONObject): String =
        (if (!f.has("topups")) "" else ", " + f.optInt("topups").let {
            if (it == 0) getString(R.string.topups_none) else resources.getQuantityString(R.plurals.topups, it, it)
        }) + triesText(f)

    /** ", 3 attempts" when the feeder needed more than one attempt to get its discs home in the serving (a jammed
     *  close reopened, the magnet searched further, a back-off; user 2026-12-07: "need to report attempt count if
     *  more then one attempt was done to serve"); "" for one attempt or a board before it */
    private fun triesText(f: JSONObject): String =
        f.optInt("tries", 1).let { if (it > 1) ", " + getString(R.string.tries, it) else "" }

    /** the picked board's status (user 2026-11-26: no "online", nothing the row already says, no next check-in;
     *  "maybe leave last checkin as well", "more important info to the bottom"): "Last check-in: 17:52",
     *  "Last feed: 17:40" (or what failed), "Next feed: 22:00" */
    private fun line(j: JSONObject): String {
        val seen = j.getLong("last_seen_s")
        val zone = java.time.ZoneId.systemDefault()
        val checkin = if (seen < 0) getString(R.string.mine_never)
                      else getString(R.string.mine_checkin, feedAt(java.time.ZonedDateTime.now(zone).minusSeconds(seen)))
        val last = j.optJSONObject("last_feed")?.let {
            val at = feedAt(java.time.Instant.ofEpochSecond(it.optLong("at")).atZone(zone))
            when (it.optString("result")) {
                "ok" -> getString(R.string.mine_last_ok, at, portionName(it)) + topupsText(it)   // the size (user 2026-12-05)
                "short" -> getString(R.string.mine_last_short, at) + topupsText(it)
                else -> getString(R.string.mine_last_failed, at, FeedAlarm.reason(this, it.optString("result"))) + triesText(it)
            }
        } ?: getString(R.string.mine_last_none)
        // the next feeding as the server works it out from the schedule (unix s, 0: none planned)
        val feed = j.optLong("next_feed", 0)
        val next = if (feed <= 0) getString(R.string.mine_no_feed)
                   else getString(R.string.mine_feed, feedAt(java.time.Instant.ofEpochSecond(feed).atZone(zone)))
        return listOf(checkin, last, next).joinToString("\n")   // the most important last (user)
    }

    /** a feeding's time in the phone's format: "17:00", "tomorrow 07:00", "yesterday 22:00", or with its date
     *  further away */
    private fun feedAt(at: java.time.ZonedDateTime): String {
        val ms = at.toInstant().toEpochMilli()
        val time = android.text.format.DateFormat.getTimeFormat(this).format(java.util.Date(ms))
        return when (Schedule.dayOffset(at, java.time.ZonedDateTime.now(at.zone))) {
            0L -> time
            1L -> getString(R.string.feed_tomorrow, time)
            -1L -> getString(R.string.feed_yesterday, time)
            else -> android.text.format.DateUtils.formatDateTime(this, ms, android.text.format.DateUtils.FORMAT_SHOW_TIME or
                android.text.format.DateUtils.FORMAT_SHOW_DATE or android.text.format.DateUtils.FORMAT_ABBREV_MONTH)
        }
    }

    // ---------------- the alarm panel (DESIGN.md 11, tests/test125) ----------------

    /** what is wrong with a board, the most important first (DESIGN.md 9.3): the server's open alarm by its reason
     *  (switched off for its battery, out of food, stuck, a feeding never reported), else offline (not for a minute
     *  after an action's answer for that board), else battery low;
     *  null: nothing */
    private fun problemOf(id: String): String? {
        val a = alarms[id]
        val fresh = note?.takeIf { it.first == id && SystemClock.elapsedRealtime() < it.third } != null
        when (devState[id]) {                // the server's state machine decides (see devState)
            "shutdown" -> return "shutdown"
            "empty" -> return "empty"
            "stuck" -> return "stuck"
            "short" -> return "short"
            "offline" -> return if (a == null && fresh) null else "offline"   // not over a fresh answer (below)
            "battery_low" -> return "battery"
            "ok", "new" -> return null
        }
        return when {
            a != null -> when (a.first) {
                "shutdown", "battery" -> "shutdown"
                "empty" -> "empty"
                "short" -> "short"
                "noreport" -> "offline"
                else -> "stuck"
            }
            // not while the last action's answer for this board is fresh (a minute): just set up or its Wi-Fi changed,
            // the server still counts it offline until its next check-in, and the tall card pushed the row and the
            // answer off the screen (seen in test106 with a server that calls a board offline after 6 s, 2026-11-27)
            (offlineSince[id] ?: 0) > 0 && note?.takeIf { it.first == id && SystemClock.elapsedRealtime() < it.third } == null -> "offline"
            batteryLow[id] == true -> "battery"
            else -> null
        }
    }

    /** the picked board's problem card on top of the Feeders screen, as the server has it (read with the list every
     *  10 s: it goes when the server's state does): a title, what happened, what to do, and the one thing to tap:
     *  Retry / Feed now (one serving at its next check-in), Set up again (the setup screen, this board allowed);
     *  Dismiss only where it means something (stuck, a feeding never reported). Out of food, switched off and battery
     *  low stay until the feeder itself is fine again */
    private fun drawAlarm() {
        val panel = findViewById<View>(R.id.alarm_panel)
        val kind = problemOf(selected)
        panel.visibility = if (kind == null) View.GONE else View.VISIBLE
        if (kind == null)
            return
        val a = alarms[selected]
        val time = { s: Long -> if (s > 0) feedAt(java.time.Instant.ofEpochSecond(s).atZone(java.time.ZoneId.systemDefault()))
                                else getString(R.string.checkin_unknown) }
        val missed = missedFeeds[selected] ?: 0
        val notGiven = a?.let { if (missed > 1) getString(R.string.problem_missed, missed, time(it.second))
                                else getString(R.string.problem_missed_one, time(it.second)) }
        val title: String; val text: String; val steps: Int; val primary: Int?; val dismiss: Boolean
        when (kind) {
            "shutdown" -> {
                title = getString(R.string.shutdown_title, selected)
                text = listOfNotNull(getString(if (a?.first == "battery") R.string.battery_feed_text else R.string.shutdown_text,
                                               time(a?.second ?: 0)), notGiven.takeIf { missed > 0 }).joinToString(" ")
                steps = R.string.shutdown_steps; primary = null; dismiss = false
            }
            "empty" -> {
                title = getString(R.string.empty_title, selected)
                text = notGiven.orEmpty()
                steps = R.string.empty_steps; primary = R.string.feed_now; dismiss = false
            }
            "short" -> {                 // fed less than its portion (user 2026-12-04): Feed now gives more
                title = getString(R.string.short_title, selected)
                text = listOf(FeedAlarm.reason(this, "short"), time(a?.second ?: 0)).joinToString(" ")
                steps = R.string.short_steps; primary = R.string.feed_now; dismiss = true
            }
            "offline" -> {
                title = getString(R.string.offline_card_title, selected)
                val since = offlineSince[selected]?.takeIf { it > 0 } ?: (System.currentTimeMillis() / 1000 - 0)
                text = listOfNotNull(getString(R.string.offline_since_text, if ((offlineSince[selected] ?: 0) > 0) time(since)
                                                                            else getString(R.string.checkin_unknown)),
                                     notGiven.takeIf { a != null }).joinToString(" ")
                steps = R.string.offline_steps; primary = R.string.setup_again; dismiss = a != null
            }
            "battery" -> {
                title = getString(R.string.battery_title, selected)
                val mv = batteryMv[selected]
                text = if (mv != null) getString(R.string.battery_low_text, BatteryIcon.percent(mv),
                                                 String.format(java.util.Locale.US, "%.2f", mv / 1000.0))
                       else getString(R.string.battery_low_unknown)
                steps = R.string.battery_steps; primary = null; dismiss = false
            }
            else -> {
                val battery = a?.first == "stuck_battery"   // stuck on a low battery: charge, not clean (2026-12-06)
                title = getString(if (battery) R.string.stuck_battery_title else R.string.stuck_title, selected)
                text = listOfNotNull(FeedAlarm.reason(this, a?.first.orEmpty()), notGiven).joinToString(" ")
                steps = if (battery) R.string.stuck_battery_steps else R.string.stuck_steps
                primary = R.string.retry; dismiss = true
            }
        }
        Log.i(TAG, "problem $selected $kind")           // the tests read the card's kind
        findViewById<TextView>(R.id.alarm_title).text = title
        findViewById<TextView>(R.id.alarm_text).text = text
        findViewById<TextView>(R.id.alarm_steps).setText(steps)
        val first = findViewById<Button>(R.id.feed_again)
        val second = findViewById<Button>(R.id.all_clear)
        findViewById<View>(R.id.alarm_buttons).visibility = if (primary == null && !dismiss) View.GONE else View.VISIBLE
        first.visibility = if (primary == null) View.GONE else View.VISIBLE
        primary?.let { first.setText(it) }
        // one asked feeding waits at most: Retry / Feed now off until the board took it
        first.isEnabled = if (kind == "offline") may(selected, "setup") ?: true
                          else !feedSending && (may(selected, "feed") ?: !feedWaits(selected))
        second.visibility = if (may(selected, "dismiss") ?: dismiss) View.VISIBLE else View.GONE
        second.setText(R.string.dismiss)
        second.isEnabled = !feedSending
    }

    /** the offline card's Set up again: the setup screen (Bluetooth near the feeder, or the USB cable), this board
     *  listed although it is one of mine */
    private fun setupAgain(id: String) {
        Log.i(TAG, "set up again $id")
        resetup = id
        openSetup(null)
    }

    /** Feed again (POST /v1/devices/<id>/feed-again): the board feeds at its next check-in, which the open alarm keeps
     *  at 15 s; All clear (POST /v1/devices/<id>/clear): the alarm closed, the normal check-in again. Each says what
     *  the server answered; no answer: said so, nothing shown as done */
    private fun alarmAction(id: String, again: Boolean, portion: String? = null) {
        mainStatus.busy(getString(R.string.busy_sending))
        feedSending = true
        feedNowButton.isEnabled = false
        findViewById<View>(R.id.feed_again).isEnabled = false
        findViewById<View>(R.id.all_clear).isEnabled = false
        Thread {
            val (code, j) = try {
                val c = Api.open("/v1/devices/$id/${if (again) "feed-again" else "clear"}" +
                    (portion?.let { "?portion=$it" } ?: ""))
                c.requestMethod = "POST"
                c.connectTimeout = 5000
                c.readTimeout = 5000
                val code = c.responseCode
                val j = if (code == 200) JSONObject(c.inputStream.bufferedReader().use { it.readText() }) else null
                c.disconnect()
                code to j
            } catch (e: Exception) {
                -1 to null
            }
            runOnUiThread {
                Log.i(TAG, "${if (again) "feed again" else "all clear"} $id: $code")   // test125
                mainStatus.busy(null)
                feedSending = false
                val text = when {
                    code != 200 -> getString(R.string.err_alarm_action)
                    again -> j?.optInt("within_s", -1)?.takeIf { it >= 0 }?.let { getString(R.string.feed_again_within, id, it) }
                        ?: getString(R.string.feed_again_at, id, checkinAt(j?.optLong("at", 0) ?: 0))
                    else -> getString(R.string.all_clear_done, id, checkinAt(nextAt[id] ?: 0))
                }
                note = Triple(id, text, SystemClock.elapsedRealtime() + 60_000L)
                if (code == 200) {
                    // the server took the command: the card and the notification go at once, for Retry / Feed now as
                    // for Dismiss (user 2026-11-27: "pressing retry should hide popup", "pressing dismiss also",
                    // "same problem with feed now"); the server closed the alarm with it, the board gets the order at
                    // its next contact and acknowledges with its report; a feeding that fails again is a new alarm
                    alarms.remove(id)
                    FeedAlarm.acknowledge(this, id)
                    // the state after the command, from its answer: the card and the buttons at once, not at the
                    // next refresh (tests/test135: the card stayed as "The feeding failed ()" until then)
                    j?.optString("state")?.takeIf { it.isNotEmpty() }?.let { st ->
                        devState[id] = st
                        devActions[id] = j.optJSONArray("actions")?.let { a -> (0 until a.length()).map { a.getString(it) }.toSet() } ?: emptySet()
                    }
                }
                shown = ""
                shownRows = ""
                render()
                loadMine()
            }
        }.start()
    }

    // ---------------- Feed now and the History screen ----------------

    private var feedSending = false      // a Feed now / Feed again / All clear on its way to the server

    /** an asked feeding still waits for the board's check-in (the server's pending list) */
    private fun feedWaits(id: String): Boolean {
        val p = pend[id] ?: return false
        return (0 until p.length()).any { p.getJSONObject(it).optString("kind") == "feed" }
    }

    /** Feed now: one serving at the board's next check-in, asked first (a tap by mistake would feed the cat); the
     *  same request as the alarm panel's Feed again, shown in the pending list until the board took it */
    /** Feed now asks the size too (user 2026-12-04: "feed now should offer size of feeding now"): Small or Big, as
     *  the schedule's portions; the server tells the board with the order (POST .../feed-again?portion=) */
    private fun feedNow(id: String) {
        AlertDialog.Builder(this)
            .setMessage(getString(R.string.feed_now_ask, id, checkinAt(nextAt[id] ?: 0)))
            .setPositiveButton(R.string.portion_big) { _, _ -> alarmAction(id, true, Schedule.BIG) }
            .setNegativeButton(R.string.portion_small) { _, _ -> alarmAction(id, true, Schedule.SMALL) }
            .setNeutralButton(android.R.string.cancel, null)
            .show()
    }

    /** the picked board's latest feedings (GET /v1/devices/<id>/feeds), the newest first: read again every 10 s
     *  while the screen is open, a failed read tries again by itself */
    private fun openHistory(id: String) {
        onStatus = false
        ticker.removeCallbacksAndMessages(null)
        stopScan()
        stopUsb()
        closeSchedule()
        statusPanel.visibility = View.GONE
        setupPanel.visibility = View.GONE
        historyPanel.visibility = View.VISIBLE
        findViewById<TextView>(R.id.screen_title).text = getString(R.string.history_title, id)
        Log.i(TAG, "screen history $id")
        historyFor = id
        historyShown = ""
        historyList.removeAllViews()
        historyStatus.error(false)
        historyStatus.text.text = ""
        historyStatus.busy(getString(R.string.history_loading))
        readHistory()
    }

    private fun closeHistory() {
        historian.removeCallbacksAndMessages(null)
        historyFor = ""
        historyPanel.visibility = View.GONE
    }

    private fun readHistory() {
        val id = historyFor
        if (id.isEmpty())
            return
        Thread {
            val got = try {
                val c = Api.open("/v1/devices/$id/feeds?n=30")
                c.connectTimeout = 5000
                c.readTimeout = 5000
                val a = if (c.responseCode == 200) org.json.JSONArray(c.inputStream.bufferedReader().use { it.readText() }) else null
                c.disconnect()
                a?.let { (0 until it.length()).map { n -> it.getJSONObject(n) } }
            } catch (e: Exception) {
                null
            }
            runOnUiThread {
                if (historyFor != id)
                    return@runOnUiThread                  // left meanwhile
                historyStatus.busy(null)
                Log.i(TAG, "history $id read: ${got?.size ?: -1}")
                if (got == null) {
                    if (historyShown.isEmpty()) {         // nothing to show yet: said so; else the list stays
                        historyStatus.text.text = getString(R.string.history_load_failed)
                        historyStatus.error(true)
                    }
                    historian.postDelayed({ readHistory() }, 3000L)
                    return@runOnUiThread
                }
                drawHistory(got)
                historian.postDelayed({ readHistory() }, TICK_MS / timeScale)
            }
        }.start()
    }

    /** one line per feeding: when it ran (the phone's time zone and format) and "Fed" or what failed (red) */
    private fun drawHistory(feeds: List<JSONObject>) {
        val now = feeds.joinToString("|") { "${it.optLong("at")},${it.optString("result")}" } + "|"
        if (now == historyShown)
            return
        historyShown = now
        historyStatus.error(false)
        historyStatus.text.text = if (feeds.isEmpty()) getString(R.string.history_none)
                                  else getString(R.string.history_shown, feeds.size)
        historyList.removeAllViews()
        val pad = (12 * resources.displayMetrics.density).toInt()
        for (f in feeds) {
            val ok = f.optString("result") == "ok"
            val at = android.text.format.DateUtils.formatDateTime(this, f.optLong("at") * 1000,
                android.text.format.DateUtils.FORMAT_SHOW_TIME or android.text.format.DateUtils.FORMAT_SHOW_DATE or
                android.text.format.DateUtils.FORMAT_SHOW_WEEKDAY or android.text.format.DateUtils.FORMAT_ABBREV_ALL)
            historyList.addView(TextView(this).apply {
                text = "$at · ${when (f.optString("result")) {
                    "ok" -> getString(R.string.history_ok, portionName(f)) + topupsText(f)
                    "short" -> FeedAlarm.reason(context, "short") + topupsText(f)
                    else -> FeedAlarm.reason(context, f.optString("result")) + triesText(f)
                }}"
                textSize = 16f
                setPadding(pad, pad / 2, pad, pad / 2)
                if (!ok)
                    setTextColor(0xFFC62828.toInt())
            })
        }
    }

    // ---------------- the Schedule screen (DESIGN.md 9.1, 11) ----------------

    /** the picked board's four feeding times: read from the server (GET /v1/devices/<id>/schedule, 404: the default),
     *  read again every 10 s while nothing is changed here, so a change from another phone shows (skill
     *  leakcam-app-ux 8); a failed read tries again by itself */
    private fun openSchedule(id: String) {
        onStatus = false
        ticker.removeCallbacksAndMessages(null)
        stopScan()
        stopUsb()
        closeHistory()
        statusPanel.visibility = View.GONE
        setupPanel.visibility = View.GONE
        schedulePanel.visibility = View.VISIBLE
        findViewById<TextView>(R.id.screen_title).setText(R.string.schedule_title)
        Log.i(TAG, "screen schedule $id")
        scheduleFor = id
        slots = Schedule.DEFAULT
        scheduleLoaded = false
        scheduleDirty = false
        scheduleStored = false
        scheduleSaving = false
        scheduleNote = ""
        drawSchedule()
        readSchedule()
    }

    private fun closeSchedule() {
        scheduler.removeCallbacksAndMessages(null)
        scheduleFor = ""
        schedulePanel.visibility = View.GONE
    }

    private fun readSchedule() {
        val id = scheduleFor
        if (id.isEmpty())
            return
        if (!scheduleLoaded)
            scheduleStatus.busy(getString(R.string.schedule_loading))
        Thread {
            // (code, the four times or null): 200 with four valid times, 404 none stored, -1 no answer
            val (code, got) = try {
                val c = Api.open("/v1/devices/$id/schedule")
                c.connectTimeout = 5000
                c.readTimeout = 5000
                val code = c.responseCode
                val got = if (code == 200) Schedule.fromJson(JSONObject(c.inputStream.bufferedReader().use { it.readText() })) else null
                c.disconnect()
                code to got
            } catch (e: Exception) {
                -1 to null
            }
            runOnUiThread {
                if (scheduleFor != id)
                    return@runOnUiThread                  // left meanwhile
                scheduleStatus.busy(null)
                Log.i(TAG, "schedule $id read: $code ${got?.joinToString(",") { "${it.at}${if (it.on) "" else " off"}" }}")
                if (code != 200 && code != 404) {
                    if (!scheduleLoaded) {
                        scheduleStatus.text.text = getString(R.string.schedule_load_failed)
                        scheduleStatus.error(true)
                    }
                    scheduler.postDelayed({ readSchedule() }, 3000L)
                    return@runOnUiThread
                }
                if (!scheduleDirty && !scheduleSaving) {   // never over what the person is changing
                    slots = got ?: Schedule.DEFAULT
                    scheduleStored = got != null
                }
                scheduleLoaded = true
                drawSchedule()
                scheduler.postDelayed({ readSchedule() }, TICK_MS / timeScale)
            }
        }.start()
    }

    /** the rows (time in the phone's format, portion switch Small - Big, on/off switch; an off time greyed), Save (off for two equal times or while it
     *  sends) and the status text; drawn only from [slots] */
    private fun drawSchedule() {
        val fmt = android.text.format.DateFormat.getTimeFormat(this)
        slots.forEachIndexed { n, s ->
            val t = s.time
            scheduleTimes[n].text = fmt.format(java.util.Date.from(java.time.LocalDate.now().atTime(t)
                .atZone(java.time.ZoneId.systemDefault()).toInstant()))
            scheduleTimes[n].contentDescription = "${getString(R.string.schedule_row_desc, n + 1)} ${s.at}"   // the driver reads it
            scheduleTimes[n].alpha = if (s.on) 1f else 0.38f
            scheduleTimes[n].isEnabled = scheduleLoaded && !scheduleSaving
            scheduleOns[n].isChecked = s.on
            scheduleOns[n].isEnabled = scheduleLoaded && !scheduleSaving
            schedulePortions[n].isChecked = s.portion == Schedule.BIG
            schedulePortions[n].isEnabled = scheduleLoaded && !scheduleSaving
            schedulePortions[n].alpha = if (s.on) 1f else 0.38f
            schedulePortions[n].contentDescription = "${getString(R.string.schedule_portion_desc, n + 1)} ${s.portion}"
        }
        val twice = Schedule.duplicate(slots)
        scheduleSave.isEnabled = scheduleLoaded && !scheduleSaving && twice == null
        if (!scheduleLoaded || scheduleSaving)
            return
        val next = Schedule.next(slots, java.time.ZonedDateTime.now())
        val text = when {
            twice != null -> getString(R.string.schedule_twice, scheduleTimes[slots.indexOfFirst { it.at == twice }].text)
            scheduleNote.isNotEmpty() -> scheduleNote
            else -> listOf(getString(if (scheduleStored || scheduleDirty) R.string.schedule_help else R.string.schedule_default),
                           if (next == null) getString(R.string.schedule_none) else getString(R.string.schedule_next, feedAt(next)))
                .joinToString(" ")
        }
        scheduleStatus.text.text = text
        scheduleStatus.error(twice != null || scheduleNote.isNotEmpty())
    }

    /** the phone's time picker (24 h or 12 h as the phone is set) for one row; the rows then in the order of the day */
    private fun pickTime(n: Int) {
        val t = slots[n].time
        android.app.TimePickerDialog(this, { _, h, m ->
            slots = Schedule.sorted(slots.mapIndexed { i, s -> if (i == n) s.copy(at = Schedule.hhmm(h, m)) else s })
            scheduleDirty = true
            scheduleNote = ""
            drawSchedule()
        }, t.hour, t.minute, android.text.format.DateFormat.is24HourFormat(this)).show()
    }

    /** Save: PUT /v1/devices/<id>/schedule with the phone's time zone; taken: the Feeders screen with the answer in
     *  its status; not taken: said so, the times stay as typed for another Save (never shown as saved) */
    private fun saveSchedule() {
        val id = scheduleFor
        if (id.isEmpty() || !scheduleLoaded || Schedule.duplicate(slots) != null)
            return
        val send = slots
        scheduleSaving = true
        scheduleNote = ""
        drawSchedule()
        scheduleStatus.busy(getString(R.string.busy_sending))
        Thread {
            val code = putSchedule(id, send)
            runOnUiThread {
                Log.i(TAG, "schedule $id saved: $code")
                if (scheduleFor != id)
                    return@runOnUiThread
                scheduleSaving = false
                scheduleStatus.busy(null)
                if (code != 200) {
                    scheduleNote = if (code < 0) getString(R.string.schedule_not_saved) else getString(R.string.schedule_refused, code)
                    return@runOnUiThread drawSchedule()
                }
                note = Triple(id, getString(R.string.schedule_saved, id, checkinAt(nextAt[id] ?: 0)),
                              SystemClock.elapsedRealtime() + 60_000L)
                showStatus()
                loadMine()                // the next feeding from the server at once
            }
        }.start()
    }

    /** the PUT's HTTP status, -1 when the server did not answer (5 s each way: Save stays under 15 s) */
    private fun putSchedule(id: String, send: List<Schedule.Slot>): Int = try {
        val c = Api.open("/v1/devices/$id/schedule")
        c.requestMethod = "PUT"
        c.doOutput = true
        c.connectTimeout = 5000
        c.readTimeout = 5000
        c.setRequestProperty("Content-Type", "application/json")
        c.outputStream.use { it.write(Schedule.toJson(send, java.util.TimeZone.getDefault().id).toString().toByteArray()) }
        c.responseCode.also { c.disconnect() }
    } catch (e: Exception) {
        -1
    }

    /** a setup Done: the default schedule for the new board when the server has none (DESIGN.md 11: it feeds from its
     *  first day); in the background, a few tries */
    private fun defaultSchedule(id: String) = Thread {
        for (attempt in 1..3) {
            val code = try {
                val c = Api.open("/v1/devices/$id/schedule")
                c.connectTimeout = 5000
                c.readTimeout = 5000
                val code = c.responseCode
                // stored: four valid times; none: 404 (or an answer without them)
                val stored = code == 200 &&
                    Schedule.fromJson(JSONObject(c.inputStream.bufferedReader().use { it.readText() })) != null
                c.disconnect()
                when {
                    stored -> 0
                    code == 200 || code == 404 -> putSchedule(id, Schedule.DEFAULT)
                    else -> -1
                }
            } catch (e: Exception) {
                -1
            }
            Log.i(TAG, "default schedule $id: ${if (code == 0) "one stored already" else "$code"}")
            if (code == 0 || code == 200)
                return@Thread
            SystemClock.sleep(2000)
        }
    }.start()

    /** the delete goes to the server (DELETE /v1/devices/<id>): off the list of every phone, the board back to setup
     *  mode at its next check-in (410); then the server's list again. No server: nothing changes, said so */
    private fun forget(id: String) {
        AlertDialog.Builder(this)
            .setMessage(getString(R.string.delete_ask, id))
            .setPositiveButton(R.string.delete) { _, _ ->
                Thread {
                    val ok = try {
                        val c = Api.open("/v1/devices/$id")
                        c.requestMethod = "DELETE"
                        c.connectTimeout = 3000
                        c.readTimeout = 3000
                        val code = c.responseCode
                        c.disconnect()
                        code == 200 || code == 404     // 404: already deleted (from another phone)
                    } catch (e: Exception) {
                        false
                    }
                    runOnUiThread {
                        if (!ok)
                            return@runOnUiThread android.widget.Toast.makeText(this, getString(R.string.err_delete, id),
                                android.widget.Toast.LENGTH_LONG).show()
                        Log.i(TAG, "deleted $id")
                        loadMine()           // the last one deleted: the setup screen
                    }
                }.start()
            }
            .setNegativeButton(android.R.string.cancel, null)
            .show()
    }

    /** the board just stored the network: kept by its ID, then its presence asked */
    private fun remember() {
        if (boardId.isEmpty())
            return
        mine.put(boardId, JSONObject())  // registered at the server when it issued the PIN; its list confirms it
    }


    /** the list and each board's presence, from the server; logged for the tests */
    private fun refreshPresence() = loadMine()

    private fun what(uuid: UUID) = getString(when (uuid) {
        SSID -> R.string.what_ssid
        PSK -> R.string.what_psk
        else -> R.string.what_commit
    })
}
