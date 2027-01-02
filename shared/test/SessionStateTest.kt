package com.meher.jawhar.nav

import com.meher.jawhar.data.api.SrsCardDto
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlin.coroutines.Continuation
import kotlin.coroutines.EmptyCoroutineContext
import kotlin.coroutines.startCoroutine

private fun runNow(block: suspend () -> Unit) =
    block.startCoroutine(Continuation(EmptyCoroutineContext) { it.getOrThrow() })

class SessionStateTest {
    private fun card(id: Int) = SrsCardDto(id = id, item_type = "word", front = "كَتَبَ", back = "wrote", state = "review")

    @Test
    fun firstSurahEntersAndSwitches() {
        val r = ReaderState()
        assertTrue(r.enterSurah(1, "Al-Fatiha"), "first entry should switch")
        assertEquals("Al-Fatiha", r.surahName)
        assertTrue(r.loading)
    }

    @Test
    fun reenteringSameSurahKeepsYourPlace() {
        val r = ReaderState()
        r.enterSurah(2, "Al-Baqarah")
        r.popup = true
        assertFalse(r.enterSurah(2, "Al-Baqarah"), "same surah must not reset")
        assertTrue(r.popup, "word popup should survive leaving and returning")
    }

    @Test
    fun switchingSurahClearsTheOldSession() {
        val r = ReaderState()
        r.enterSurah(1, "Al-Fatiha")
        r.popup = true
        assertTrue(r.enterSurah(3, "Ali 'Imran"), "a different surah must reset")
        assertFalse(r.popup, "popup belongs to the old surah")
        assertTrue(r.loading)
        assertEquals("Ali 'Imran", r.surahName)
    }

    private fun session(vararg ids: Int) = ReviewState().apply {
        enter(Route(Dest.FlashFront))
        load(ids.map { card(it) })
    }

    @Test
    fun everyNewSessionStartsFresh() {
        val rv = session(1)
        rv.reveal()
        rv.rate(3)
        assertTrue(rv.finished)

        assertTrue(rv.enter(Route(Dest.FlashFront)), "a new visit must load new cards")
        assertTrue(rv.loading)
        assertNull(rv.card)
        assertEquals(0, rv.reviewed)
        assertFalse(rv.finished)
    }

    @Test
    fun returningToTheSameSessionKeepsYourPlace() {
        val rv = ReviewState()
        val route = Route(Dest.FlashFront)
        rv.enter(route)
        rv.load(listOf(card(1), card(2)))
        rv.rate(3)
        assertFalse(rv.enter(route))
        assertEquals(2, rv.card?.id)
    }

    @Test
    fun ratingMovesOnWithTheAnswerHidden() {
        val rv = session(1, 2)
        rv.reveal()
        rv.rate(3)
        assertFalse(rv.back)
        assertEquals(2, rv.card?.id)
    }

    @Test
    fun emptyQueueIsNotAFinishedSession() {
        val rv = session()
        assertNull(rv.card)
        assertFalse(rv.finished)
    }

    @Test
    fun resultsCountWhatTheLearnerDid() {
        val rv = session(1, 2, 3, 4)
        listOf(1, 2, 3, 4).forEach { rv.rate(it) }
        assertEquals(4, rv.reviewed)
        assertEquals(2, rv.goodOrEasy)
        assertEquals(1, rv.toRetry)
        assertEquals(75, rv.rememberedPercent)
    }

    @Test
    fun failedRatingIsKeptAndCanBeSentAgain() = runNow {
        val rv = session(1, 2)
        val first = rv.rate(3)
        rv.save(first) { _, _ -> error("offline") }
        assertEquals(listOf(first), rv.unsaved)
        assertFalse(rv.canUndo)

        var sent: Pair<Int, Int>? = null
        rv.save(first) { id, rating -> sent = id to rating; SavedReview(99, 4) }
        assertEquals(1 to 3, sent)
        assertTrue(rv.unsaved.isEmpty())
        assertEquals(4, rv.nextReviewDays)
        assertTrue(rv.canUndo)
    }

    @Test
    fun undoBringsTheCardBack() = runNow {
        val rv = session(1, 2)
        val first = rv.rate(1)
        rv.save(first) { _, _ -> SavedReview(99, 1) }
        rv.undone(first)
        assertEquals(1, rv.card?.id)
        assertTrue(rv.back)
        assertEquals(0, rv.reviewed)
    }

    @Test
    fun suspendedCardIsSkippedAndNotCounted() {
        val rv = session(1, 2)
        rv.skip()
        assertEquals(2, rv.card?.id)
        rv.skip()
        assertTrue(rv.finished)
        assertEquals(0, rv.reviewed)
        assertEquals(0, rv.rememberedPercent)
    }
}
