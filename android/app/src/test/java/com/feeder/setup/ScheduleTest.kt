package com.feeder.setup

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.ZoneId
import java.time.ZonedDateTime

/** Schedule.kt: the default, the check before Save, the JSON to and from the server, the next feeding (DESIGN.md 11) */
class ScheduleTest {
    private val riga = ZoneId.of("Europe/Riga")
    private fun at(day: Int, h: Int, m: Int) = ZonedDateTime.of(2026, 11, day, h, m, 0, 0, riga)

    @Test
    fun defaultIsFourTimesFiveHoursApartAllOn() {
        assertEquals(listOf("07:00", "12:00", "17:00", "22:00"), Schedule.DEFAULT.map { it.at })
        assertEquals(true, Schedule.DEFAULT.all { it.on })
        assertEquals(true, Schedule.DEFAULT.all { it.portion == Schedule.BIG })
        assertEquals(Schedule.COUNT, Schedule.DEFAULT.size)
    }

    @Test
    fun twoEqualTimesAreRefusedOnOrOff() {
        assertNull(Schedule.duplicate(Schedule.DEFAULT))
        val twice = Schedule.DEFAULT.toMutableList().apply { this[3] = Schedule.Slot("07:00") }
        assertEquals("07:00", Schedule.duplicate(twice))
        twice[3] = Schedule.Slot("07:00", on = false)          // an off row keeps its time: still the same time
        assertEquals("07:00", Schedule.duplicate(twice))
        twice[3] = Schedule.Slot("07:01")
        assertNull(Schedule.duplicate(twice))
    }

    @Test
    fun jsonRoundTripKeepsTimesSwitchesPortionsAndZone() {
        val slots = listOf(Schedule.Slot("07:00"), Schedule.Slot("12:30", portion = Schedule.SMALL), Schedule.Slot("17:00", on = false),
                           Schedule.Slot("22:00"))
        val j = Schedule.toJson(slots, "Europe/Riga")
        assertEquals("Europe/Riga", j.getString("zone"))
        assertEquals(false, j.getJSONArray("times").getJSONObject(2).getBoolean("on"))
        assertEquals("small", j.getJSONArray("times").getJSONObject(1).getString("portion"))
        assertEquals(slots, Schedule.fromJson(JSONObject(j.toString())))
    }

    @Test
    fun fromJsonSortsAndRejectsAnythingButFourValidTimes() {
        val unsorted = JSONObject("""{"times":[{"at":"22:00","on":true},{"at":"07:00","on":false},
            {"at":"17:00","on":true},{"at":"12:00","on":true}],"zone":"UTC"}""")
        assertEquals(listOf("07:00", "12:00", "17:00", "22:00"), Schedule.fromJson(unsorted)!!.map { it.at })
        assertNull(Schedule.fromJson(JSONObject("""{"times":[{"at":"07:00","on":true}]}""")))
        assertNull(Schedule.fromJson(JSONObject("""{"times":[{"at":"7:00"},{"at":"12:00"},{"at":"17:00"},{"at":"22:00"}]}""")))
        assertNull(Schedule.fromJson(JSONObject("""{"times":[{"at":"24:00"},{"at":"12:00"},{"at":"17:00"},{"at":"22:00"}]}""")))
        assertNull(Schedule.fromJson(JSONObject("""{"feedings":[]}""")))
    }

    @Test
    fun missingOrUnknownPortionIsBig() {
        val old = JSONObject("""{"times":[{"at":"07:00","on":true},{"at":"12:00","on":true,"portion":"small"},
            {"at":"17:00","on":true,"portion":"huge"},{"at":"22:00","on":true,"portion":"big"}],"zone":"UTC"}""")
        assertEquals(listOf("big", "small", "big", "big"), Schedule.fromJson(old)!!.map { it.portion })
    }

    @Test
    fun nextFeedingTodayThenAcrossMidnight() {
        val d = Schedule.DEFAULT
        assertEquals(at(25, 12, 0), Schedule.next(d, at(25, 9, 30)))
        assertEquals(at(25, 17, 0), Schedule.next(d, at(25, 12, 0)))      // exactly at a time: the one after it
        val late = at(25, 22, 30)
        val next = Schedule.next(d, late)!!
        assertEquals(at(26, 7, 0), next)                                    // after 22:00: tomorrow's first
        assertEquals(1L, Schedule.dayOffset(next, late))
        assertEquals(0L, Schedule.dayOffset(at(25, 23, 59), late))
    }

    @Test
    fun offTimesAreSkippedAndAllOffMeansNone() {
        val noMorning = Schedule.DEFAULT.map { if (it.at == "07:00") it.copy(on = false) else it }
        assertEquals(at(26, 12, 0), Schedule.next(noMorning, at(25, 23, 0)))
        assertNull(Schedule.next(Schedule.DEFAULT.map { it.copy(on = false) }, at(25, 8, 0)))
    }

    @Test
    fun nextAcrossSummerTimeKeepsTheLocalTime() {
        // Riga leaves summer time on 2026-10-25 at 04:00 local: 07:00 stays 07:00 on the clock
        val before = ZonedDateTime.of(2026, 10, 24, 23, 0, 0, 0, riga)
        assertEquals(ZonedDateTime.of(2026, 10, 25, 7, 0, 0, 0, riga), Schedule.next(Schedule.DEFAULT, before))
    }
}
