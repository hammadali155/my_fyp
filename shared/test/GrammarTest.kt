package com.meher.jawhar

import com.meher.jawhar.data.api.NahwTokenDto
import com.meher.jawhar.data.api.WordGrammarDto
import com.meher.jawhar.data.api.apiJson
import com.meher.jawhar.design.GrammarRole
import com.meher.jawhar.nahw.roleColor
import com.meher.jawhar.nahw.roleLabel
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class GrammarTest {
    private val part = """{"text":"أ","kind":"stem","irab_ar":"أ","irab_en":"Doer","role_key":"subject","role_en":"Doer","is_main":true,"doubt":null}"""

    @Test
    fun unknownRoleIsNeverShownAsAParticle() {
        assertEquals(GrammarRole.Other, roleColor("something_new"))
        assertEquals("Something", roleLabel("something_new", "Something"))
    }

    @Test
    fun doerObjectAndVerbHaveTheirOwnLabels() {
        assertEquals(GrammarRole.Faail, roleColor("subject"))
        assertEquals(GrammarRole.Maful, roleColor("object"))
        assertEquals(GrammarRole.Verb, roleColor("verb"))
        assertEquals("Doer", roleLabel("subject", "x"))
    }

    @Test
    fun readsWordGrammar() {
        val word = apiJson.decodeFromString<WordGrammarDto>(
            """{"word_id":1,"surah_number":1,"ayah_number":2,"text_uthmani":"أ","translation_en":null,"has_grammar":true,"facts":[{"label":"Root","value":"أ"}],"parts":[$part]}""",
        )
        assertEquals("Root", word.facts.single().label)
        assertTrue(word.parts.single().is_main)
    }

    @Test
    fun machineParsedTokenHasNoParts() {
        val token = apiJson.decodeFromString<NahwTokenDto>(
            """{"position":1,"text_uthmani":"أ","role_ar":null,"role_en":"Subject","role_key":"subject","dep_type":null,"irab":null,"head_index":0,"head_surah_number":null,"head_ayah_number":null,"sentence_index":0}""",
        )
        assertTrue(token.parts.isEmpty())
    }
}
