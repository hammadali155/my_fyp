package com.meher.jawhar.screens

import kotlin.test.Test
import kotlin.test.assertEquals

class NahwParserLabelTest {
    @Test
    fun humanizesCamelParser() {
        assertEquals("CamelParser 2.0", humanizeNahwParser("camelparser2.0"))
    }

    @Test
    fun humanizesFarasa() {
        assertEquals("Farasa", humanizeNahwParser("farasa"))
    }

    @Test
    fun passesThroughUnknownSource() {
        assertEquals("customparser", humanizeNahwParser("customparser"))
    }

    @Test
    fun corpusLabelNamesItsSourceWithoutClaimingVerification() {
        assertEquals("From the Quranic treebank", nahwResultLabel("corpus"))
    }

    @Test
    fun machineParsedLabelNamesHumanizedParser() {
        assertEquals("Machine-parsed by CamelParser 2.0 — may contain errors", nahwResultLabel("camelparser2.0"))
        assertEquals("Machine-parsed by Farasa — may contain errors", nahwResultLabel("farasa"))
    }
}
