package com.meher.jawhar

import com.meher.jawhar.data.api.VerseDto
import com.meher.jawhar.nav.ReaderMode
import com.meher.jawhar.nav.ReaderState
import com.meher.jawhar.nav.firstPages
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class ReaderStateTest {

    private fun verse(surah: Int, ayah: Int) = VerseDto(
        id = surah * 1000 + ayah,
        surah_id = surah,
        ayah_number = ayah,
        text_uthmani = "x",
    )

    @Test
    fun pagingAccumulatesUntilTotal() {
        val r = ReaderState()
        r.enterSurah(2, "Al-Baqarah")
        r.appendPage(List(50) { verse(2, it + 1) }, total = 120, page = 1)
        assertEquals(50, r.verses.size)
        assertTrue(r.hasMore)
        r.appendPage(List(50) { verse(2, it + 51) }, total = 120, page = 2)
        assertEquals(100, r.verses.size)
        assertTrue(r.hasMore)
        r.appendPage(List(20) { verse(2, it + 101) }, total = 120, page = 3)
        assertEquals(120, r.verses.size)
        assertFalse(r.hasMore)
    }

    @Test
    fun pageOneReplacesPreviousContent() {
        val r = ReaderState()
        r.enterSurah(2, "Al-Baqarah")
        r.appendPage(listOf(verse(2, 1)), total = 286, page = 1)
        r.appendPage(listOf(verse(2, 51)), total = 286, page = 2)
        r.appendPage(listOf(verse(2, 1)), total = 286, page = 1)
        assertEquals(listOf(1), r.verses.map { it.ayah_number })
    }

    @Test
    fun openedSurahIsKeptAndNeedsNoReload() {
        val r = ReaderState()
        r.enterSurah(2, "Al-Baqarah")
        r.appendPage(List(20) { verse(2, it + 1) }, total = 286, page = 1)
        r.loading = false
        r.enterSurah(1, "Al-Fatiha")
        assertTrue(r.loading)
        r.appendPage(listOf(verse(1, 1)), total = 7, page = 1)

        assertTrue(r.enterSurah(2, "Al-Baqarah"))

        assertEquals(20, r.verses.size)
        assertTrue(r.hasMore)
        assertFalse(r.loading, "a surah that was already opened shows at once")
    }

    @Test
    fun surahThatNeverLoadedIsNotKept() {
        val r = ReaderState()
        r.enterSurah(2, "Al-Baqarah")
        r.enterSurah(1, "Al-Fatiha")
        r.enterSurah(2, "Al-Baqarah")
        assertTrue(r.loading)
    }

    @Test
    fun firstLoadReachesTheAyahToShow() {
        assertEquals(listOf(1 to 20), firstPages(null))
        assertEquals(listOf(1 to 20), firstPages(7))
        assertEquals(listOf(1 to 60), firstPages(41))
        assertEquals(listOf(1 to 100, 2 to 100, 3 to 100), firstPages(255))
    }

    @Test
    fun nextPageFollowsWhatIsLoaded() {
        val r = ReaderState()
        r.enterSurah(2, "Al-Baqarah")
        r.appendPage(List(60) { verse(2, it + 1) }, total = 286, page = 1)
        assertEquals(4, r.nextPage)
    }

    @Test
    fun enterJuzSwitchesModeAndResets() {
        val r = ReaderState()
        r.enterSurah(1, "Al-Fatiha")
        r.appendPage(listOf(verse(1, 1)), total = 7, page = 1)
        assertTrue(r.enterJuz(1, "Juz 1"))
        assertEquals(ReaderMode.Juz, r.mode)
        assertEquals(1, r.juzNumber)
        assertTrue(r.verses.isEmpty())
        assertEquals(0, r.total)
        assertEquals(0, r.page)
        assertFalse(r.enterJuz(1, "Juz 1"), "same juz must not reset")
    }
}
