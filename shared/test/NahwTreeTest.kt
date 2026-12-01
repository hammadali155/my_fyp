package com.meher.jawhar.nahw

import com.meher.jawhar.data.api.NahwTokenDto
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class NahwTreeTest {
    private fun token(
        position: Int,
        head: Int?,
        sentence: Int? = 0,
        headSurah: Int? = null,
        headAyah: Int? = null,
    ) = NahwTokenDto(
        position = position,
        text_uthmani = "word$position",
        role_ar = null,
        role_en = "Role $position",
        role_key = "subject",
        dep_type = null,
        irab = null,
        head_index = head,
        head_surah_number = headSurah,
        head_ayah_number = headAyah,
        sentence_index = sentence,
    )

    @Test
    fun nestsChildrenUnderTheirHead() {
        val forest = buildNahwForest(
            listOf(
                token(1, head = 2),
                token(2, head = 0),
                token(3, head = 2),
            )
        )

        assertEquals(1, forest.size)
        val root = forest.single().roots.single()
        assertEquals(2, root.token.position)
        assertEquals(listOf(1, 3), root.children.map { it.token.position })
    }

    @Test
    fun keepsSentencesSeparateAndInReadingOrder() {
        val forest = buildNahwForest(
            listOf(
                token(3, head = 0, sentence = 1),
                token(1, head = 0, sentence = 0),
                token(2, head = 1, sentence = 0),
            )
        )

        assertEquals(listOf(0, 1), forest.map { it.index })
        assertEquals(1, forest[0].roots.single().token.position)
        assertEquals(listOf(2), forest[0].roots.single().children.map { it.token.position })
        assertEquals(3, forest[1].roots.single().token.position)
    }

    @Test
    fun treatsCorpusSentinelMinusOneAsSentenceRoot() {
        val forest = buildNahwForest(listOf(token(1, head = -1)))

        assertEquals(1, forest.single().roots.single().token.position)
    }

    @Test
    fun treatsCorpusElidedHeadZeroAsSentenceRoot() {
        val forest = buildNahwForest(listOf(token(1, head = 0)))

        assertEquals(1, forest.single().roots.single().token.position)
    }

    @Test
    fun marksHeadsThatPointIntoAnotherVerse() {
        val forest = buildNahwForest(
            listOf(
                token(1, head = 1, headSurah = 2, headAyah = 254),
                token(2, head = 1, headSurah = 2, headAyah = 255),
            ),
            surahNumber = 2,
            ayahNumber = 255,
        )

        val sentence = forest.single()
        assertEquals(listOf(1), sentence.roots.map { it.token.position })
        assertEquals(listOf(2), sentence.roots.single().children.map { it.token.position })
        val crossVerse = sentence.roots.single().crossVerse
        assertNotNull(crossVerse)
        assertEquals(2, crossVerse.surah)
        assertEquals(254, crossVerse.ayah)
        assertEquals(1, crossVerse.position)
        assertNull(sentence.roots.single().children.single().crossVerse)
    }

    @Test
    fun breaksCyclesWithoutLosingTokens() {
        val forest = buildNahwForest(
            listOf(
                token(1, head = 2),
                token(2, head = 1),
            )
        )

        val sentence = forest.single()
        assertEquals(1, sentence.roots.single().token.position)
        assertEquals(listOf(2), sentence.roots.single().children.map { it.token.position })
    }

    @Test
    fun attachesOrphansAndHeadsInOtherSentencesToTheSentenceRoot() {
        val forest = buildNahwForest(
            listOf(
                token(1, head = 99),
                token(2, head = 1, sentence = 1),
            )
        )

        assertEquals(2, forest.size)
        assertTrue(forest.all { it.roots.size == 1 })
    }
}
