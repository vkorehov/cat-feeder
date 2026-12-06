package com.feeder.setup

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.util.Log
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * The app's own updates (user 2026-12-04: shared from our server, not Google Play; server/app.go, android/publish.sh).
 * Every time the app comes to the front (at most every CHECK_MS, so the return from the download does not ask twice)
 * it asks GET <server>/v1/app; a version_code above this build's offers the new version (Download opens
 * <server>/app/feeder.apk in the browser, which downloads it and hands it to the installer; Later: not offered again
 * until the app is started anew). No answer, nothing published or nothing newer: silent.
 * Until 2026-12-06 it asked at most every 6 h and Later hid a version for good: with several versions in a day the
 * new one was not offered (user: "why new version download is not offered every time?").
 */
object Update {
    private const val TAG = "FeederUpdate"
    private const val CHECK_MS = 30_000L
    private var asking = false
    private var checked = 0L                 // elapsedRealtime of the last check
    private var later = 0                    // the version_code answered with Later, until the app starts anew

    fun check(a: Activity) {
        val now = android.os.SystemClock.elapsedRealtime()
        if (asking || (checked != 0L && now - checked < CHECK_MS))
            return
        checked = now
        Thread {
            val got = try {
                val c = URL("${BuildConfig.SERVER}/v1/app").openConnection() as HttpURLConnection
                c.connectTimeout = 5000
                c.readTimeout = 5000
                try {
                    if (c.responseCode == 200) JSONObject(c.inputStream.bufferedReader().use { it.readText() }) else null
                } finally {
                    c.disconnect()
                }
            } catch (e: Exception) {
                Log.i(TAG, "no answer: ${e.javaClass.simpleName}")
                null
            } ?: return@Thread
            val code = got.optInt("version_code")
            val name = got.optString("version_name")
            Log.i(TAG, "server has $code ($name), this is ${BuildConfig.VERSION_CODE}")
            if (code <= BuildConfig.VERSION_CODE || later == code)
                return@Thread
            val url = BuildConfig.SERVER + got.optString("url", "/app/feeder.apk")
            a.runOnUiThread {
                if (a.isFinishing || asking)
                    return@runOnUiThread
                asking = true
                AlertDialog.Builder(a)
                    .setTitle(a.getString(R.string.update_title, name))
                    .setMessage(R.string.update_text)
                    .setPositiveButton(R.string.update_download) { _, _ ->
                        a.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
                    }
                    .setNegativeButton(R.string.update_later) { _, _ -> later = code }
                    .setOnDismissListener { asking = false }
                    .show()
            }
        }.start()
    }
}
