package com.meher.jawhar.screens

import com.meher.jawhar.data.api.VerseDto
import kotlin.test.Test
import kotlin.test.assertEquals

class NahwExampleTest {
    @Test
    fun usesCorpusTextVerbatim() {
        val uthmani = "ٱلْحَمْدُ لِلَّهِ رَبِّ ٱلْعَٰلَمِينَ"
        val verse = VerseDto(
            id = 1,
            surah_id = 1,
            ayah_number = 2,
            text_uthmani = uthmani,
            text_imlaei = "الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ",
        )
        val example = nahwExample("Al-Fatiha 1:2", verse)
        assertEquals(uthmani, example.text)
        assertEquals("Al-Fatiha 1:2", example.ref)
    }
}
