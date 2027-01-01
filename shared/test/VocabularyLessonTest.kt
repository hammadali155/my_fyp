package com.meher.jawhar

import com.meher.jawhar.data.api.LessonDetailResponseDto
import com.meher.jawhar.data.api.QuizQuestionDto
import com.meher.jawhar.data.api.apiJson
import com.meher.jawhar.vocabulary.lessonTitle
import com.meher.jawhar.vocabulary.vocabularyContent
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

class VocabularyLessonTest {
    private fun lesson(content: String) = apiJson.decodeFromString<LessonDetailResponseDto>(
        """{"id":4,"title":"Writing · أ","module":"vocabulary","level":"beginner","sequence":4,"root":"كتب","est_minutes":10,"content":$content,"status":"available"}""",
    )

    @Test
    fun readsWordsWithTheirAyat() {
        val content = lesson(
            """{"version":2,"kind":"root","root":"كتب","root_letters":"ك ت ب","occurrences":12,"surah_count":3,"percent_of_quran":0.02,"words":[{"word_id":7,"text_uthmani":"أ","gloss":"a book","description":"Noun","count":9,"examples":[{"word_id":7,"verse_id":1,"meaning":"a book","surah_number":2,"ayah_number":5,"text_uthmani":"أ ب","translation_en":"t","words":[{"word_id":7,"text_uthmani":"أ"},{"word_id":8,"text_uthmani":"ب"}]}]}]}""",
        ).vocabularyContent()

        val word = content.taught.single()
        assertEquals("a book", word.gloss)
        assertEquals(5, word.examples.single().ayah_number)
        assertEquals(2, word.examples.single().words.size)
        assertEquals("ك ت ب", content.root_letters)
    }

    @Test
    fun oldLessonStillListsItsForms() {
        val content = lesson(
            """{"root":"كتب","occurrences":12,"forms":[{"word_id":7,"text_uthmani":"أ","gloss":null,"count":9,"lemma":null,"pos_tag":"N"}],"example":null}""",
        ).vocabularyContent()

        assertEquals(1, content.taught.size)
        assertTrue(content.taught.single().examples.isEmpty())
    }

    @Test
    fun titleSplitsIntoMeaningAndWord() {
        assertEquals("He said" to "قَالَ", lessonTitle("He said · قَالَ"))
        assertEquals("Who and what" to null, lessonTitle("Who and what"))
    }

    @Test
    fun gapQuestionKeepsTheMissingWordEmpty() {
        val question = apiJson.decodeFromString<QuizQuestionDto>(
            """{"index":3,"type":"fill_blank","prompt":"Which?","options":[],"verse":{"surah_number":2,"ayah_number":5,"translation_en":"t","words":[{"word_id":1,"text_uthmani":"أ"},{"word_id":null,"text_uthmani":null}]},"highlight_word_id":null}""",
        )

        assertEquals(listOf("أ", null), question.verse?.words?.map { it.text_uthmani })
        assertNull(question.highlight_word_id)
    }
}
