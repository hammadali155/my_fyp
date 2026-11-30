package com.meher.jawhar.data.api

import kotlinx.serialization.encodeToString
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

    @Test
    fun parsesLeaderboard() {
        val raw = """{"period":"weekly","week_start":"2026-11-30","entries":[{"rank":1,"user_id":2,"name":"Alice","xp":120,"is_current_user":false}],"current_user":{"rank":4,"user_id":1,"name":"Demo Learner","xp":40,"is_current_user":true}}"""
        val dto = json.decodeFromString<LeaderboardResponseDto>(raw)
        assertEquals("weekly", dto.period)
        assertEquals("2026-11-30", dto.week_start)
        assertEquals(1, dto.entries[0].rank)
        assertEquals(4, dto.current_user?.rank)
    }

    @Test
    fun parsesDailyChallenge() {
        val raw = """{"challenge_date":"2026-11-30","challenge_key":"daily-2026-11-30","prompt":"Which root?","word_id":1,"word_text":"بِسْمِ","verse_id":1,"surah_number":1,"ayah_number":1,"verse_text_uthmani":"بِسْمِ ٱللَّهِ","options":[{"id":"1","text":"سمو"},{"id":"2","text":"رحم"}],"completed":false}"""
        val dto = json.decodeFromString<DailyChallengeResponseDto>(raw)
        assertEquals("daily-2026-11-30", dto.challenge_key)
        assertEquals(1, dto.word_id)
        assertEquals(2, dto.options.size)
        assertEquals(false, dto.completed)
    }

    @Test
    fun challengeCompletionRequestUsesBackendFieldNames() {
        val raw = json.encodeToString(DailyChallengeCompleteRequestDto("daily-2026-11-30", "42"))
        assertTrue(raw.contains("\"challenge_key\""))
        assertTrue(raw.contains("\"option_id\""))
    }
}
