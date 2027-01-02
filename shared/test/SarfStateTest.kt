package com.meher.jawhar

import com.meher.jawhar.data.api.WordDto
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.JNav
import com.meher.jawhar.nav.Route
import com.meher.jawhar.nav.SarfState
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class SarfStateTest {
    private val word = WordDto(id = 7, position = 1, text_uthmani = "قَالَ")

    @Test
    fun startsEmpty() {
        assertEquals("", SarfState().word)
    }

    @Test
    fun opensWithTheWordTappedInTheQuran() {
        val s = SarfState()
        assertTrue(s.enter(Route(Dest.Sarf, word)))
        assertEquals("قَالَ", s.word)
        assertEquals(7, s.wordId)
    }

    @Test
    fun comingBackKeepsWhatTheLearnerTyped() {
        val s = SarfState()
        val route = Route(Dest.Sarf, word)
        s.enter(route)
        s.edit("كتب")
        assertNull(s.wordId, "typed text is no longer that Quran word")
        assertFalse(s.enter(route))
        assertEquals("كتب", s.word)
    }

    @Test
    fun tappingTheSameWordAgainAnalysesItAgain() {
        val s = SarfState()
        s.enter(Route(Dest.Sarf, word))
        s.edit("كتب")
        assertTrue(s.enter(Route(Dest.Sarf, word)))
        assertEquals(7, s.wordId)
    }

    @Test
    fun replaceSwapsTheScreenWithoutGrowingTheStack() {
        val nav = JNav(Dest.Learn)
        nav.go(Dest.Lesson, 1)
        nav.replace(Dest.Lesson, 2)
        assertEquals(2, nav.stack.size)
        assertEquals(2, nav.currentArg)
        nav.back()
        assertEquals(Dest.Learn, nav.current)
    }
}
