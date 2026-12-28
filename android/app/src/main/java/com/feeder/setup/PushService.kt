package com.feeder.setup

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.util.Log
import com.google.firebase.messaging.FirebaseMessaging
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/**
 * The server's push (Firebase Cloud Messaging, DESIGN.md 11; server/README.md, fcm.go, watch.go): it
 * arrives with the app closed.
 *   feed_failed {id, reason, at}  the failed-feeding alarm (FeedAlarm: full screen, vibration until acknowledged, no sound)
 *   offline {id, since}           the feeder missed its check-in: a normal high-priority notification (tests/test127)
 *   online {id, since}            heard from again: the offline notice taken away, nothing shown
 * The phone's FCM token goes to the server at every start and on every new token (PUT /v1/phones/<phone>/token).
 * Without the Firebase project's app/google-services.json in the build there is no Firebase: register() logs it and
 * nothing is pushed (the debug build's FeedAlarm.TestTrigger still shows every kind).
 */
class PushService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) = handle(this, message.data)

    override fun onNewToken(token: String) = send(this, token)

    companion object {
        const val TAG = "FeederPush"
        const val PRESENCE_CHANNEL = "presence"
        const val BATTERY_CHANNEL = "battery"
        const val MECHANICAL_CHANNEL = "mechanical"
        const val EXTRA_BOARD = "board"         // MainActivity: this board picked on the Feeders screen

        /** one message, from FCM or the bench's trigger */
        fun handle(context: Context, data: Map<String, String>) {
            Log.i(TAG, "push ${data["type"]} ${data["id"]} ${data["reason"].orEmpty()}")
            when (data["type"]) {
                "feed_failed" -> FeedAlarm.show(context, data)
                "battery_low" -> batteryLow(context, data["id"].orEmpty(), data["mv"]?.toIntOrNull() ?: -1)
                "mechanical" -> mechanical(context, data["id"].orEmpty())
                "offline", "online" -> presence(context, data["type"] == "online", data["id"].orEmpty(),
                                                data["since"]?.toLongOrNull() ?: 0)
            }
        }

        fun register(context: Context) {
            try {
                FirebaseMessaging.getInstance().token.addOnSuccessListener { send(context, it) }
                    .addOnFailureListener { Log.w(TAG, "no FCM token: ${it.message}") }
            } catch (e: IllegalStateException) {       // no FirebaseApp: built without google-services.json
                Log.w(TAG, "no Firebase in this build: no push (${e.message})")
            }
        }

        /** the phone as the server knows its user: its Android ID; a debug build on the bench can be another phone
         *  (`settings put global feeder_phone_id <16 hex>`: a phone with no boards, the person's list kept) */
        @android.annotation.SuppressLint("HardwareIds")     // the Android ID is the phone's name at the server
        fun phoneId(context: Context): String {
            if (BuildConfig.DEBUG)
                android.provider.Settings.Global.getString(context.contentResolver, "feeder_phone_id")
                    ?.takeIf { it.matches(Regex("[0-9a-f]{16}")) }?.let { return it }
            return android.provider.Settings.Secure.getString(context.contentResolver,
                                                              android.provider.Settings.Secure.ANDROID_ID).orEmpty()
        }

        private fun send(context: Context, token: String) {
            val phone = phoneId(context)
            Thread {
                val code = Api.call("/v1/phones/$phone/token", "PUT", org.json.JSONObject().put("token", token)).first
                Log.i(TAG, "token sent: $code")                 // -1: no answer, sent again at the next start
            }.start()
        }

        /** the battery low on the cell (the server: once, and again with each serving until it charges): a normal
         *  high-priority notification, one per feeder; a tap opens the Feeders screen with that feeder picked, where
         *  the card says how to charge it */
        fun batteryLow(context: Context, id: String, mv: Int) {
            val nm = context.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(BATTERY_CHANNEL, context.getString(R.string.battery_channel),
                                                             NotificationManager.IMPORTANCE_HIGH))
            val open = android.app.PendingIntent.getActivity(context, ("battery$id").hashCode(),
                android.content.Intent(context, MainActivity::class.java).putExtra(EXTRA_BOARD, id)
                    .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP),
                android.app.PendingIntent.FLAG_IMMUTABLE or android.app.PendingIntent.FLAG_UPDATE_CURRENT)
            val text = if (mv >= 0) context.getString(R.string.battery_note_text, BatteryIcon.percent(mv))
                       else context.getString(R.string.battery_note_text_unknown)
            nm.notify(("battery$id").hashCode(), Notification.Builder(context, BATTERY_CHANNEL)
                .setSmallIcon(R.drawable.ic_alert)
                .setContentTitle(context.getString(R.string.battery_note_title, id))
                .setContentText(text)
                .setStyle(Notification.BigTextStyle().bigText(text))
                .setContentIntent(open)
                .setAutoCancel(true)
                .build())
            Log.i(TAG, "battery low $id $mv mV")
        }

        /** a feeding was served but its return never saw the home magnet (the server, with each such serving; user
         *  2026-12-28, a loose top part): a normal notification, one per feeder; a tap opens the Feeders screen with
         *  that feeder picked, where the card says what to check. It goes when the server's state does */
        fun mechanical(context: Context, id: String) {
            val nm = context.getSystemService(NotificationManager::class.java)
            nm.createNotificationChannel(NotificationChannel(MECHANICAL_CHANNEL, context.getString(R.string.mechanical_channel),
                                                             NotificationManager.IMPORTANCE_HIGH))
            val open = android.app.PendingIntent.getActivity(context, ("mechanical$id").hashCode(),
                android.content.Intent(context, MainActivity::class.java).putExtra(EXTRA_BOARD, id)
                    .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP),
                android.app.PendingIntent.FLAG_IMMUTABLE or android.app.PendingIntent.FLAG_UPDATE_CURRENT)
            val text = context.getString(R.string.mechanical_note_text)
            nm.notify(("mechanical$id").hashCode(), Notification.Builder(context, MECHANICAL_CHANNEL)
                .setSmallIcon(R.drawable.ic_alert)
                .setContentTitle(context.getString(R.string.mechanical_note_title, id))
                .setContentText(text)
                .setStyle(Notification.BigTextStyle().bigText(text))
                .setContentIntent(open)
                .setAutoCancel(true)
                .build())
            Log.i(TAG, "mechanical $id")
        }

        /** a feeder silent for an hour: a normal notification (no alarm screen, no alarm sound), one per feeder; a tap
         *  opens the Feeders screen with that feeder picked. Back (online): the offline notice is taken away and
         *  nothing shown (user 2026-12-12: "alert on phone should clear automatically device is back and present") */
        fun presence(context: Context, online: Boolean, id: String, since: Long) {
            val nm = context.getSystemService(NotificationManager::class.java)
            if (online) {
                nm.cancel(("presence$id").hashCode())
                Log.i(TAG, "presence $id online since $since: offline notice cleared")
                return
            }
            nm.createNotificationChannel(NotificationChannel(PRESENCE_CHANNEL, context.getString(R.string.presence_channel),
                                                             NotificationManager.IMPORTANCE_HIGH))
            val open = android.app.PendingIntent.getActivity(context, ("presence$id").hashCode(),
                android.content.Intent(context, MainActivity::class.java).putExtra(PushService.EXTRA_BOARD, id)
                    .addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP),
                android.app.PendingIntent.FLAG_IMMUTABLE or android.app.PendingIntent.FLAG_UPDATE_CURRENT)
            val time = if (since > 0) android.text.format.DateFormat.getTimeFormat(context).format(java.util.Date(since * 1000))
                       else "?"
            nm.notify(("presence$id").hashCode(), Notification.Builder(context, PRESENCE_CHANNEL)
                .setSmallIcon(R.drawable.ic_alert)
                .setContentTitle(context.getString(R.string.offline_title, id))
                .setContentText(context.getString(R.string.offline_text, time))
                .setContentIntent(open)
                .setAutoCancel(true)
                .build())
            Log.i(TAG, "presence $id offline since $since")
        }
    }
}
