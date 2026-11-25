package com.feeder.setup

import android.app.Activity
import android.graphics.Color
import android.os.Bundle
import android.util.Log
import android.view.Gravity
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/** the failed-feeding alarm's full screen, shown over the lock screen (DESIGN.md 11);
 *  "I see it" stops the alarm and opens the app on that feeder (its alarm panel: Feed again, All clear) */
class AlertActivity : Activity() {
    private var board = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // over the lock screen, the screen on: the manifest's attributes from Android 8.1, the window's flags on 8.0
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.O_MR1) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
        } else {
            @Suppress("DEPRECATION")
            window.addFlags(android.view.WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or
                            android.view.WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
        }
        board = intent.getStringExtra(FeedAlarm.EXTRA_ID).orEmpty()
        val pad = (24 * resources.displayMetrics.density).toInt()
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setPadding(pad, pad, pad, pad)
            setBackgroundColor(Color.rgb(176, 0, 32))
            addView(TextView(context).apply {
                text = intent.getStringExtra(FeedAlarm.EXTRA_TITLE) ?: getString(R.string.alarm_title, board)
                textSize = 32f
                setTextColor(Color.WHITE)
                gravity = Gravity.CENTER
            })
            addView(TextView(context).apply {
                text = intent.getStringExtra(FeedAlarm.EXTRA_TEXT).orEmpty()
                textSize = 20f
                setTextColor(Color.WHITE)
                gravity = Gravity.CENTER
                setPadding(0, pad, 0, pad)
            })
            addView(Button(context).apply {
                id = R.id.alert_ack                 // the test driver taps it (BleOp `alarm`)
                setText(R.string.alert_ack)
                textSize = 22f
                setOnClickListener { acknowledge() }
            })
        })
        Log.i(FeedAlarm.TAG, "alarm screen $board")
        registerReceiver(close, android.content.IntentFilter(FeedAlarm.ACTION_CLOSE), closeFlag())
    }

    /** the app's own broadcast only; the flag takes effect from Android 13, older ones ignore it */
    @android.annotation.SuppressLint("InlinedApi")
    private fun closeFlag() = RECEIVER_NOT_EXPORTED

    private val close = object : android.content.BroadcastReceiver() {
        override fun onReceive(c: android.content.Context, i: android.content.Intent) = finish()
    }

    override fun onDestroy() {
        unregisterReceiver(close)
        super.onDestroy()
    }

    /** the alarm off, then the app on this feeder: picked on the Feeders screen, its alarm panel on top */
    private fun acknowledge() {
        FeedAlarm.acknowledge(this, board)
        startActivity(android.content.Intent(this, MainActivity::class.java).apply {
            putExtra(PushService.EXTRA_BOARD, board)
            flags = android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_SINGLE_TOP
        })
        finish()
    }
}
