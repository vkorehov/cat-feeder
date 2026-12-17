package com.feeder.setup

import org.json.JSONArray
import org.json.JSONObject
import java.time.LocalTime
import java.time.ZonedDateTime
import java.time.temporal.ChronoUnit

/**
 * A feeder's schedule as the app shows and sends it (DESIGN.md 9.1, 11; user 2026-11-25): exactly four feeding times
 * of the day in the phone's time zone, each on or off (an off time keeps its value, greyed) and each with its portion,
 * small or big (user 2026-12-04: big the default; the board fills to the 60 % beam, LEVEL2, once for small, twice for big).
 * Default 07:00, 12:00, 17:00, 22:00, all on, all big: the first at 7 AM, then every 5 h, no night feeding. Kept on
 * the server (`PUT /v1/devices/<id>/schedule` {"times":[{"at":"HH:MM","on":true,"portion":"big"}, x4],
 * "zone":"<IANA zone>"}), which works out the next feeding and its portion. Pure logic, no Android (unit tests:
 * src/test/.../ScheduleTest.kt).
 */
object Schedule {
    const val COUNT = 4

    const val SMALL = "small"
    const val BIG = "big"

    /** one feeding time: "HH:MM" (24 h), whether it feeds and how much ([SMALL] or [BIG]) */
    data class Slot(val at: String, val on: Boolean = true, val portion: String = BIG) {
        val time: LocalTime get() = LocalTime.parse(at)
    }

    val DEFAULT = listOf(Slot("07:00"), Slot("12:00"), Slot("17:00"), Slot("22:00"))

    private val HHMM = Regex("([01][0-9]|2[0-3]):[0-5][0-9]")

    fun hhmm(hour: Int, minute: Int) = "%02d:%02d".format(hour, minute)

    /** the time given twice (on or off: each row its own time), null when all four differ */
    fun duplicate(slots: List<Slot>): String? =
        slots.groupBy { it.at }.entries.firstOrNull { it.value.size > 1 }?.key

    /** in the order of the day, as the rows show them */
    fun sorted(slots: List<Slot>) = slots.sortedBy { it.at }

    fun toJson(slots: List<Slot>, zone: String): JSONObject = JSONObject()
        .put("times", JSONArray().apply { for (s in slots) put(JSONObject().put("at", s.at).put("on", s.on).put("portion", s.portion)) })
        .put("zone", zone)

    /** the server's answer: exactly four valid times, else null (shown as the default); a missing portion is big (a
     *  schedule stored before portions), an unknown one too */
    fun fromJson(j: JSONObject): List<Slot>? {
        val a = j.optJSONArray("times") ?: return null
        if (a.length() != COUNT)
            return null
        val slots = (0 until a.length()).map { a.optJSONObject(it) ?: return null }
            .map { Slot(it.optString("at"), it.optBoolean("on", true), if (it.optString("portion") == SMALL) SMALL else BIG) }
        if (slots.any { !HHMM.matches(it.at) })
            return null
        return sorted(slots)
    }

    /** the next feeding after [now] in [now]'s zone (today's later ones, else tomorrow's first), null when all are off */
    fun next(slots: List<Slot>, now: ZonedDateTime): ZonedDateTime? = slots.filter { it.on }
        .map { s -> now.with(s.time).truncatedTo(ChronoUnit.MINUTES).let { if (it.isAfter(now)) it else it.plusDays(1) } }
        .minOrNull()

    /** days from [now]'s date to [at]'s, in [now]'s zone: 0 today, 1 tomorrow */
    fun dayOffset(at: ZonedDateTime, now: ZonedDateTime): Long =
        ChronoUnit.DAYS.between(now.toLocalDate(), at.withZoneSameInstant(now.zone).toLocalDate())
}
