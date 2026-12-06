package com.feeder.setup

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.os.Build
import android.util.Log

/**
 * The failed-feeding alarm (DESIGN.md 11, user 2026-11-25: "failed feeding produces alarm on phone, same as with
 * leaks"; tests/test125): a full-screen alert over the lock screen
 * (AlertActivity, like an alarm clock), the emergency attention signal repeating until acknowledged (FLAG_INSISTENT),
 * vibration, through silent mode (the alarm stream) and Do Not Disturb (the channel bypasses it once the person allowed
 * DND access). The server pushes it once when a feeding fails (`feed_failed`: id, reason, at; PushService).
 */
object FeedAlarm {
    // a channel's sound is fixed once it exists: a new sound needs a new channel ID. So is its Do Not Disturb bypass:
    // setBypassDnd(true) counts only if the app has DND access when the channel is first made, and a channel deleted
    // and made again comes back with its old settings. So the channel ID depends on the access:
    // "_dnd" once granted, made then with the bypass
    private const val BASE = "feed_alarm"
    // the bench's quiet nights (user 2026-11-07): debug builds with `settings put global feeder_quiet 1` post
    // the alarm on a channel without sound or vibration; everything else the same
    private const val QUIET_BASE = "feed_alarm_quiet"
    fun channelId(context: Context) = if (dndAccess(context)) "${BASE}_dnd" else BASE
    fun quietChannelId(context: Context) = if (dndAccess(context)) "${QUIET_BASE}_dnd" else QUIET_BASE
    private val ALL = listOf(BASE, "${BASE}_dnd", QUIET_BASE, "${QUIET_BASE}_dnd")
    const val EXTRA_ID = "id"
    const val EXTRA_TEXT = "text"
    const val EXTRA_TITLE = "title"
    const val ACTION_TEST_ALERT = "com.feeder.setup.TEST_ALERT"
    const val ACTION_TEST_ACK = "com.feeder.setup.TEST_ACK"
    const val ACTION_CLOSE = "com.feeder.setup.ALERT_CLOSE"   // the open alarm screens close
    const val TAG = "FeederAlarm"

    /** one notification per board: its ID's hash, so a second failure of the same board replaces the first */
    private fun notificationId(id: String) = id.hashCode()

    fun quiet(context: Context) = BuildConfig.DEBUG &&
        android.provider.Settings.Global.getInt(context.contentResolver, "feeder_quiet", 0) == 1

    fun channel(context: Context) {
        val nm = context.getSystemService(NotificationManager::class.java)
        val main = channelId(context)
        val quietId = quietChannelId(context)
        ALL.filter { it != main && it != quietId }.forEach { nm.deleteNotificationChannel(it) }  // the other access's
        if (quiet(context) && nm.getNotificationChannel(quietId) == null)
            nm.createNotificationChannel(NotificationChannel(quietId, "Feeding alarms (bench, quiet)",
                                                             NotificationManager.IMPORTANCE_HIGH).apply {
                setSound(null, null)
                enableVibration(false)
                lockscreenVisibility = Notification.VISIBILITY_PUBLIC
                setBypassDnd(true)
            })
        if (nm.getNotificationChannel(main) != null)
            return
        nm.createNotificationChannel(NotificationChannel(main, context.getString(R.string.alarm_channel),
                                                         NotificationManager.IMPORTANCE_HIGH).apply {
            description = context.getString(R.string.alarm_channel_about)
            // the emergency alert's attention signal (853 + 960 Hz, WEA cadence: res/raw/feed_alarm.wav),
            // by its name, not R.raw's number: the channel keeps the URI it was made with
            setSound(android.net.Uri.parse("android.resource://${context.packageName}/raw/feed_alarm"),
                     AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM)
                         .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
            enableVibration(true)
            vibrationPattern = longArrayOf(0, 800, 400, 800, 400, 800)
            lockscreenVisibility = Notification.VISIBILITY_PUBLIC
            setBypassDnd(true)          // takes effect only with the person's DND access (asked at setup Done)
        })
    }

    /** the failure in words (the server's `reason`, a feeding report's result or the watchdog's `noreport`) */
    fun reason(context: Context, reason: String): String = when (reason) {
        "stall" -> context.getString(R.string.alarm_why_stall)
        "stuck_battery" -> context.getString(R.string.alarm_why_stuck_battery)
        "home" -> context.getString(R.string.alarm_why_home)
        "empty" -> context.getString(R.string.alarm_why_empty)
        "battery" -> context.getString(R.string.alarm_why_battery)
        "nofood" -> context.getString(R.string.alarm_why_nofood)
        "short" -> context.getString(R.string.alarm_why_short)
        "reset" -> context.getString(R.string.alarm_why_reset)
        "noreport" -> context.getString(R.string.alarm_why_noreport)
        "shutdown" -> context.getString(R.string.alarm_why_shutdown)
        else -> context.getString(R.string.alarm_why_other, reason)
    }

    /** the alarm's and the problem card's title for a reason: stuck, out of food, switched off, offline */
    fun title(context: Context, reason: String, id: String): String = context.getString(when (reason) {
        "stall", "home", "nofood" -> R.string.stuck_title
        "stuck_battery" -> R.string.stuck_battery_title
        "empty" -> R.string.empty_title
        "short" -> R.string.short_title
        "battery", "shutdown" -> R.string.shutdown_title
        "noreport" -> R.string.offline_card_title
        else -> R.string.alarm_title
    }, id)

    /** the alarm for one board from the server's message `{"type":"feed_failed","id","reason","at"}`: which feeder,
     *  what failed, when */
    fun show(context: Context, data: Map<String, String>) {
        val id = data["id"] ?: "?"
        val at = data["at"]?.toLongOrNull()?.let { it * 1000 } ?: System.currentTimeMillis()
        val time = android.text.format.DateFormat.getTimeFormat(context).format(java.util.Date(at))
        val title = title(context, data["reason"].orEmpty(), id)
        val text = listOf(reason(context, data["reason"].orEmpty()), time).joinToString("\n")
        channel(context)
        val open = Intent(context, AlertActivity::class.java).apply {
            putExtra(EXTRA_ID, id)
            putExtra(EXTRA_TITLE, title)
            putExtra(EXTRA_TEXT, text)
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val pi = PendingIntent.getActivity(context, notificationId(id), open,
                                           PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(context, if (quiet(context)) quietChannelId(context) else channelId(context))
            .setSmallIcon(R.drawable.ic_alert)
            .setContentTitle(title)
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setCategory(Notification.CATEGORY_ALARM)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOngoing(true)                       // only acknowledging ends it
            .setFullScreenIntent(pi, true)
            .setContentIntent(pi)
            .build()
        n.flags = n.flags or Notification.FLAG_INSISTENT   // the sound repeats until acknowledged
        context.getSystemService(NotificationManager::class.java).notify(notificationId(id), n)
        Log.i(TAG, "alarm $id ${data["reason"]} shown, full screen allowed ${fullScreenAllowed(context)}, dnd access ${dndAccess(context)}")
    }

    fun acknowledge(context: Context, id: String) = acknowledge(context, notificationId(id))

    private fun acknowledge(context: Context, nid: Int) {
        context.getSystemService(NotificationManager::class.java).cancel(nid)
        Log.i(TAG, "alarm $nid acknowledged")
    }

    fun fullScreenAllowed(context: Context) = Build.VERSION.SDK_INT < 34 ||
        context.getSystemService(NotificationManager::class.java).canUseFullScreenIntent()

    fun dndAccess(context: Context) =
        context.getSystemService(NotificationManager::class.java).isNotificationPolicyAccessGranted

    /** the bench's trigger, debug builds only (tests/test125, test127), the same message as the server's push:
     *  `adb shell am broadcast -a com.feeder.setup.TEST_ALERT -p com.feeder.setup --es type feed_failed --es id <id>
     *  --es reason stall [--es at <unix s>]` (type `offline` with `--es since <unix s>`, or `online`, for the silence
     *  notices); `com.feeder.setup.TEST_ACK` clears every notification of the app and closes the alarm screens */
    class TestTrigger : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (!BuildConfig.DEBUG)
                return
            if (intent.action == ACTION_TEST_ACK) {
                context.getSystemService(NotificationManager::class.java).activeNotifications
                    .forEach { acknowledge(context, it.id) }
                context.sendBroadcast(Intent(ACTION_CLOSE).setPackage(context.packageName))
                return
            }
            PushService.handle(context, listOf("type", "id", "reason", "at", "since", "mv")
                .mapNotNull { k -> intent.getStringExtra(k)?.let { k to it } }.toMap() +
                ("type" to (intent.getStringExtra("type") ?: "feed_failed")))
        }
    }
}
