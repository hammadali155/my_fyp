package com.meher.jawhar

import com.meher.jawhar.curriculum.PracticeState
import com.meher.jawhar.curriculum.isArabic
import com.meher.jawhar.curriculum.masteryProgress
import com.meher.jawhar.data.api.ExerciseAnswerResponseDto
import com.meher.jawhar.data.api.PracticeResponseDto
import com.meher.jawhar.data.api.SurahGoalResponseDto
import com.meher.jawhar.data.api.apiJson
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class CurriculumTest {
    private val verse = """{"surah_number":112,"ayah_number":2,"text_uthmani":"أ ب","translation_en":null,"words":[{"word_id":7,"text_uthmani":"أ"}]}"""

    private fun exercise(id: Int) =
        """{"id":$id,"prompt":"Which?","highlight_word_id":7,"verse":$verse,"options":[{"id":"ism","text":"Noun"},{"id":"fil","text":"Verb"}]}"""

    private val practice = PracticeState(
        apiJson.decodeFromString<PracticeResponseDto>("""{"concept":"word-types","exercises":[${exercise(1)},${exercise(2)}]}""").exercises,
    )

    private fun answer(id: Int, correct: Boolean, xp: Int = 0, unlocked: List<String> = emptyList()) =
        ExerciseAnswerResponseDto(id, correct, "ism", "Because.", if (correct) 0.96 else 0.3, id, xp > 0, xp, unlocked)

    @Test
    fun parsesTheGoalResponse() {
        val raw = """{"surah_number":112,"name_arabic":"أ","name_transliteration":"Al-Ikhlas","verses":[$verse],"concepts":[{"slug":"kana","title":"Kana","title_ar":"أ","strand":"nahw","sequence":6,"summary":"s","status":"locked","mastery":0.0,"attempts":0,"requires":["lam-jussive"],"review_status":"draft"}],"mastered":2,"total":6,"next_concept":null}"""
        val goal = apiJson.decodeFromString<SurahGoalResponseDto>(raw)
        assertEquals("locked", goal.concepts.single().status)
        assertEquals(7, goal.verses.single().words.single().word_id)
        assertNull(goal.next_concept)
    }

    @Test
    fun cannotMoveOnBeforeAnswering() {
        assertEquals(0, practice.next().index)
        assertEquals(0, practice.select("ism").next().index)
    }

    @Test
    fun answerLocksTheChoiceUntilTheNextQuestion() {
        val answered = practice.select("fil").answered(answer(1, correct = false))
        assertEquals("fil", answered.select("ism").selected)
        assertEquals(1, answered.answered(answer(1, correct = true)).results.size)
        val next = answered.next()
        assertEquals(2, next.current?.id)
        assertNull(next.selected)
        assertNull(next.result)
    }

    @Test
    fun answerForAnotherExerciseIsIgnored() {
        assertNull(practice.answered(answer(2, correct = true)).result)
    }

    @Test
    fun summaryAddsUpTheRound() {
        val done = practice
            .answered(answer(1, correct = false)).next()
            .answered(answer(2, correct = true, xp = 20, unlocked = listOf("kana"))).next()
        assertTrue(done.finished)
        assertEquals(1, done.correctCount)
        assertEquals(20, done.xpEarned)
        assertEquals(listOf("kana"), done.unlocked)
        assertTrue(done.mastered)
    }

    @Test
    fun masteryBarIsFullOnlyWhenMastered() {
        assertEquals(1f, masteryProgress(0.5, mastered = true))
        assertTrue(masteryProgress(0.99, mastered = false) < 1f)
    }

    @Test
    fun arabicOptionsAreDetected() {
        assertTrue(isArabic("قُلْ"))
        assertFalse(isArabic("Noun (اسم)"))
    }
}
