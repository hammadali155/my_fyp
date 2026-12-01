package com.meher.jawhar.data

private val POS_LABELS: Map<String, String> = mapOf(
    "N" to "Noun",
    "PN" to "Proper noun",
    "ADJ" to "Adjective",
    "IMPN" to "Imperative verbal noun",
    "PRON" to "Personal pronoun",
    "DEM" to "Demonstrative pronoun",
    "REL" to "Relative pronoun",
    "T" to "Time adverb",
    "LOC" to "Location adverb",
    "V" to "Verb",
    "P" to "Preposition",
    "EMPH" to "Emphatic lām prefix",
    "IMPV" to "Imperative lām prefix",
    "PRP" to "Purpose lām prefix",
    "CONJ" to "Coordinating conjunction",
    "SUB" to "Subordinating conjunction",
    "ACC" to "Accusative particle",
    "AMD" to "Amendment particle",
    "ANS" to "Answer particle",
    "AVR" to "Aversion particle",
    "CAUS" to "Particle of cause",
    "CERT" to "Particle of certainty",
    "CIRC" to "Circumstantial particle",
    "COM" to "Comitative particle",
    "COND" to "Conditional particle",
    "EQ" to "Equalization particle",
    "EXH" to "Exhortation particle",
    "EXL" to "Explanation particle",
    "EXP" to "Exceptive particle",
    "FUT" to "Future particle",
    "INC" to "Inceptive particle",
    "INT" to "Particle of interpretation",
    "INTG" to "Interrogative particle",
    "NEG" to "Negative particle",
    "PREV" to "Preventive particle",
    "PRO" to "Prohibition particle",
    "REM" to "Resumption particle",
    "RES" to "Restriction particle",
    "RET" to "Retraction particle",
    "RSLT" to "Result particle",
    "SUP" to "Supplemental particle",
    "SUR" to "Surprise particle",
    "VOC" to "Vocative particle",
    "INL" to "Quranic initials",
)

fun posLabel(code: String?): String? {
    if (code == null) return null
    POS_LABELS[code]?.let { return it }
    if (code.startsWith("V")) return "Verb"
    if (code.startsWith("N") || code == "PN") return "Noun"
    if (code.contains("PART") || code.contains("PRON")) return "Particle / pronoun"
    return code.replace('_', ' ').lowercase().replaceFirstChar { it.uppercase() }
}
