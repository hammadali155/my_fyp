package com.meher.jawhar.data.api

import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class ApiModelsTest {
    private val json = Json { ignoreUnknownKeys = true; isLenient = true }

    @Test
    fun parsesSurahList() {
        val raw = """{"items":[{"id":1,"number":1,"name_arabic":"الفاتحة","name_transliteration":"Al-Fatihah","name_english":"The Opener","revelation_place":"Makkah","verse_count":7}],"total":1}"""
        val dto = json.decodeFromString<SurahListDto>(raw)
        assertEquals(1, dto.total)
        assertEquals("Al-Fatihah", dto.items[0].name_transliteration)
    }

    @Test
    fun parsesAnalyzeResponseWithNewFields() {
        val raw = """{"word":"كتب","normalized":"كتب","root":"كتب","lemma":"كَتَبَ","pos_tag":"verb","pattern":"1َ2َ3َ","source":"camel","is_quranic":false}"""
        val dto = json.decodeFromString<AnalyzeResponseDto>(raw)
        assertEquals("كتب", dto.root)
        assertEquals("camel", dto.source)
    }

    @Test
    fun parsesSrsDue() {
        val raw = """{"cards":[{"id":1,"item_type":"vocabulary","front":"f","back":"b","hint":null,"word_id":1,"state":"new"}],"total":1,"new_count":1,"learning_count":0,"review_count":0}"""
        val dto = json.decodeFromString<SrsDueDto>(raw)
        assertEquals(1, dto.total)
        assertEquals("new", dto.cards[0].state)
    }

    @Test
    fun parsesBadgeList() {
        val raw = """{"items":[{"slug":"first_review","label":"First Review","icon":"star","earned":true,"earned_at":null}],"total":1,"earned_count":1}"""
        val dto = json.decodeFromString<BadgeListResponseDto>(raw)
        assertEquals(1, dto.earned_count)
        assertEquals("first_review", dto.items[0].slug)
    }

    @Test
    fun parsesBackendLoginResponseWithApiJson() {
        val raw = """{"user":{"id":2,"email":"demo@jawhar.app","name":"Demo Learner","role":"user","native_lang":"en","ui_lang":"en","level":"beginner","learning_goal":"quran","streak_days":14,"xp":1086,"is_active":true,"onb_complete":true,"created_at":"2026-11-24T13:07:34.473412"},"tokens":{"access_token":"a","refresh_token":"r","token_type":"bearer","expires_in":1800}}"""
        val dto = apiJson.decodeFromString<AuthResponseDto>(raw)
        assertEquals(2, dto.user.id)
        assertEquals("Demo Learner", dto.user.name)
        assertEquals(1800, dto.tokens.expires_in)
    }

    @Test
    fun parsesBackendNahwParseResponseWithApiJson() {
        val raw = """{"source":"corpus","tokens":[{"position":1,"text_uthmani":"ٱلْحَمْدُ","role_ar":"root","role_en":"Sentence root","role_key":"root","dep_type":"root","irab":"مرفوع","head_index":-1,"head_surah_number":null,"head_ayah_number":null,"sentence_index":2},{"position":2,"text_uthmani":"لِلَّهِ","role_ar":"مجرور","role_en":"Genitive","role_key":"genitive","dep_type":"gen","irab":"مجرور","head_index":-1,"head_surah_number":null,"head_ayah_number":null,"sentence_index":2},{"position":3,"text_uthmani":"رَبِّ","role_ar":"بدل","role_en":"Appositive","role_key":"appositive","dep_type":"App","irab":"مجرور","head_index":2,"head_surah_number":1,"head_ayah_number":2,"sentence_index":2},{"position":4,"text_uthmani":"ٱلْعَٰلَمِينَ","role_ar":"مضاف إليه","role_en":"Mudaf ilayhi (possessor)","role_key":"mudaf_ilayhi","dep_type":"Poss","irab":"مجرور","head_index":3,"head_surah_number":1,"head_ayah_number":2,"sentence_index":2}]}"""
        val dto = apiJson.decodeFromString<NahwParseResponseDto>(raw)
        assertEquals("corpus", dto.source)
        assertEquals(4, dto.tokens.size)
        assertEquals("mudaf_ilayhi", dto.tokens[3].role_key)
        assertEquals(3, dto.tokens[3].head_index)
    }

    @Test
    fun nahwParseRequestDefaultsParserToNull() {
        val dto = NahwParseRequestDto(text = "x")
        assertEquals(false, dto.is_quranic)
        assertEquals(null, dto.parser)
    }

    @Test
    fun nahwParseRequestSerializesParserSelection() {
        val raw = apiJson.encodeToString(NahwParseRequestDto(text = "x", parser = "farasa"))
        assertTrue(raw.contains("\"parser\":\"farasa\""))
    }
}
