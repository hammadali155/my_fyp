package com.meher.jawhar.nahw

import com.meher.jawhar.design.GrammarRole

private class RoleStyle(val label: String, val color: GrammarRole)

private val STYLES = mapOf(
    "verb" to RoleStyle("Verb", GrammarRole.Verb),
    "mubtada" to RoleStyle("Mubtada", GrammarRole.Mubtada),
    "khabar" to RoleStyle("Khabar", GrammarRole.Khabar),
    "subject" to RoleStyle("Doer", GrammarRole.Faail),
    "naib_fail" to RoleStyle("Passive subject", GrammarRole.Faail),
    "object" to RoleStyle("Object", GrammarRole.Maful),
    "absolute_object" to RoleStyle("Absolute object", GrammarRole.Maful),
    "reason" to RoleStyle("Reason", GrammarRole.Maful),
    "circumstantial" to RoleStyle("State", GrammarRole.Maful),
    "specifier" to RoleStyle("Specifier", GrammarRole.Maful),
    "exception" to RoleStyle("Exception", GrammarRole.Maful),
    "ism_inna" to RoleStyle("Ism of inna", GrammarRole.Mubtada),
    "ism_kana" to RoleStyle("Ism of kana", GrammarRole.Mubtada),
    "ism_kada" to RoleStyle("Ism of kada", GrammarRole.Mubtada),
    "ism_particle" to RoleStyle("Ism", GrammarRole.Mubtada),
    "adjective" to RoleStyle("Adjective", GrammarRole.Nat),
    "appositive" to RoleStyle("Substitute", GrammarRole.Nat),
    "conjoined" to RoleStyle("Joined", GrammarRole.Nat),
    "emphasis" to RoleStyle("Emphasis", GrammarRole.Nat),
    "mudaf_ilayhi" to RoleStyle("Possessor", GrammarRole.Mudaf),
    "genitive" to RoleStyle("After preposition", GrammarRole.Mudaf),
    "vocative" to RoleStyle("Called", GrammarRole.Maful),
    "adverb" to RoleStyle("Time or place", GrammarRole.Maful),
    "particle" to RoleStyle("Particle", GrammarRole.Harf),
    "preposition" to RoleStyle("Preposition", GrammarRole.Harf),
    "condition" to RoleStyle("Condition", GrammarRole.Harf),
    "interrogative" to RoleStyle("Question", GrammarRole.Harf),
)

/** Colour for a role; an unknown role is neutral and never shown as a particle. */
fun roleColor(roleKey: String): GrammarRole = STYLES[roleKey]?.color ?: GrammarRole.Other

fun roleLabel(roleKey: String, fallback: String): String = STYLES[roleKey]?.label ?: fallback
