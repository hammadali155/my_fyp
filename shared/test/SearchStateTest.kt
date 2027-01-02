package com.meher.jawhar

import com.meher.jawhar.data.api.QuranSearchResponseDto
import com.meher.jawhar.data.api.SearchItemDto
import com.meher.jawhar.data.api.SurahDto
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.Route
import com.meher.jawhar.nav.SearchState
import com.meher.jawhar.nav.quranTextScale
import com.meher.jawhar.nav.surahMatches
import kotlin.coroutines.Continuation
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.coroutines.startCoroutine
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class SearchStateTest {
    private fun runNow(block: suspend () -> Unit) =
        block.startCoroutine(Continuation(EmptyCoroutineContext) { it.getOrThrow() })

    private fun page(vararg ayat: Int) =
        QuranSearchResponseDto("q", 3, ayat.map { SearchItemDto(1, "The Opener", null, it, "x") })

    @Test
    fun startsWithTheTypedWordsAndKeepsResultsOnReturn() = runNow {
        val s = SearchState()
        val route = Route(Dest.Search, "mercy")
        s.enter(route)
        assertEquals("mercy", s.query)
        s.load("mercy", 1) { _, _ -> page(1, 2) }
        s.enter(route)
        assertEquals(2, s.results.size)
        s.enter(Route(Dest.Search, "light"))
        assertTrue(s.results.isEmpty())
        assertEquals("light", s.query)
    }

    @Test
    fun morePagesAreAdded() = runNow {
        val s = SearchState()
        s.load("q", 1) { _, _ -> page(1, 2) }
        s.load("q", s.nextPage) { _, number -> assertEquals(2, number); page(3) }
        assertEquals(listOf(1, 2, 3), s.results.map { it.ayah_number })
        assertEquals(3, s.total)
    }

    @Test
    fun failedSearchIsNotShownAsNoResults() = runNow {
        val s = SearchState()
        s.load("q", 1) { _, _ -> error("offline") }
        assertTrue(s.failed)
        s.load("q", 1) { _, _ -> page(1) }
        assertFalse(s.failed)
    }

    @Test
    fun surahIsFoundByNameArabicOrNumber() {
        val cow = SurahDto(2, 2, "البقرة", "Al-Baqarah", "The Cow", null, 286)
        listOf("", "baqa", "cow", "البقرة", "2").forEach { assertTrue(surahMatches(cow, it), it) }
        assertFalse(surahMatches(cow, "3"))
    }

    @Test
    fun textSizeSliderKeepsTheDesignedSizeAtItsDefault() {
        assertEquals(1f, quranTextScale(0.6f), 0.001f)
        assertTrue(quranTextScale(0f) < 1f && quranTextScale(1f) > 1f)
    }
}
