package com.meher.jawhar.data.api

import kotlinx.serialization.json.Json
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class GamificationDtoTest {
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    @Test
    fun parsesProgressSummary() {
        val raw = """{"level":"beginner","xp_total":1086,"xp_weekly":140,"streak_days":14,"active_days":6,"badges_earned":3,"badges_total":9,"weekly_xp":[{"date":"2026-11-24","label":"T","xp":20}]}"""
        val dto = json.decodeFromString<ProgressSummaryDto>(raw)
        assertEquals(1086, dto.xp_total)
        assertEquals(140, dto.xp_weekly)
        assertEquals(14, dto.streak_days)
        assertEquals(1, dto.weekly_xp.size)
        assertEquals(20, dto.weekly_xp[0].xp)
    }

    @Test
    fun weeklyDaysDefaultToAnEmptyList() {
        val dto = json.decodeFromString<ProgressSummaryDto>("""{"level":"beginner","xp_total":0,"xp_weekly":0,"streak_days":0,"active_days":0,"badges_earned":0,"badges_total":0}""")
        assertTrue(dto.weekly_xp.isEmpty())
    }
}
