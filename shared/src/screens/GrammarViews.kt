package com.meher.jawhar.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.meher.jawhar.curriculum.isArabic
import com.meher.jawhar.curriculum.leftToRight
import com.meher.jawhar.data.api.WordFactDto
import com.meher.jawhar.data.api.WordPartDto
import com.meher.jawhar.design.*
import com.meher.jawhar.nahw.roleColor

const val GRAMMAR_SOURCE_NOTE = "From the Extended Quranic Treebank. Not yet checked by an Arabic teacher."

/** The i'rab of a word, part by part, in Arabic and English. */
@Composable
fun WordParts(parts: List<WordPartDto>) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val shown = parts.filterNot { it.irab_en.startsWith("Definite article") }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        shown.forEach { part ->
            val color = roleColor(part.role_key).color(c)
            Row(
                Modifier.fillMaxWidth().clip(SquircleShape(20.dp)).background(color.copy(alpha = 0.1f)).padding(horizontal = 14.dp, vertical = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Box(Modifier.size(8.dp).clip(CircleShape).background(color))
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    JArabic(part.irab_ar, t.arabicBody, c.onSurface, Modifier.fillMaxWidth(), TextAlign.Start)
                    JText(leftToRight(part.irab_en), t.bodyS, c.onSurfaceVariant)
                }
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    if (part.text.isNotEmpty()) JArabic(part.text, t.arabicQuranM, if (part.kind == "hidden") c.onSurfaceSubtle else c.onSurface)
                    if (part.kind == "hidden") JText("not written", t.labelS, c.onSurfaceSubtle)
                }
            }
        }
        if (parts.any { it.doubt != null }) {
            JBanner(JBannerKind.Warning, "Needs checking", "The source data contradicts itself here, so this i'rab is not certain.")
        }
    }
}

@Composable
fun WordFacts(facts: List<WordFactDto>) {
    val c = Jawhar.colors
    val t = Jawhar.type
    JCard(Modifier.fillMaxWidth(), padding = 8.dp) {
        facts.forEach { fact ->
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                JText(fact.label, t.labelM, c.onSurfaceSubtle, Modifier.weight(1f))
                if (isArabic(fact.value)) JArabic(fact.value, t.arabicQuranM, c.onSurface)
                else JText(fact.value, t.titleS, c.onSurface)
            }
        }
    }
}
