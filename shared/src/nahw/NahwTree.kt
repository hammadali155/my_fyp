package com.meher.jawhar.nahw

import com.meher.jawhar.data.api.NahwTokenDto

data class NahwHeadRef(val surah: Int, val ayah: Int, val position: Int)

data class NahwNode(
    val token: NahwTokenDto,
    val children: List<NahwNode> = emptyList(),
    val crossVerse: NahwHeadRef? = null,
)

data class NahwSentence(
    val index: Int,
    val roots: List<NahwNode>,
)

/**
 * Turn the flat Nahw token list into one dependency forest per sentence.
 *
 * Machine parses use `head_index == 0` for the sentence root; corpus rows use
 * `-1` (sentence root or self-clitic) and `0` (elided head). Heads outside the
 * current sentence, unknown positions and cycles are attached as roots rather
 * than dropped. A head in another verse is reported through [NahwNode.crossVerse]
 * and is never linked to a same-position token in this verse.
 */
fun buildNahwForest(
    tokens: List<NahwTokenDto>,
    surahNumber: Int? = null,
    ayahNumber: Int? = null,
): List<NahwSentence> {
    val sorted = tokens.sortedBy { it.position }
    return sorted
        .groupBy { it.sentence_index ?: 0 }
        .map { (index, group) -> NahwSentence(index, buildSentence(group, surahNumber, ayahNumber)) }
}

private fun buildSentence(
    tokens: List<NahwTokenDto>,
    surahNumber: Int?,
    ayahNumber: Int?,
): List<NahwNode> {
    val byPosition = tokens.associateBy { it.position }
    val crossVerse = tokens.associate { it.position to crossVerseHead(it, surahNumber, ayahNumber) }

    val parent = HashMap<Int, Int?>()
    for (token in tokens) {
        val head = token.head_index
        parent[token.position] = when {
            head == null || head <= 0 || head == token.position -> null
            crossVerse[token.position] != null -> null
            head !in byPosition -> null
            else -> head
        }
    }

    for (token in tokens) {
        val seen = mutableSetOf<Int>()
        var current: Int? = token.position
        while (current != null) {
            if (!seen.add(current)) {
                parent[current] = null
                break
            }
            current = parent[current]
        }
    }

    val childrenByParent = HashMap<Int, MutableList<NahwTokenDto>>()
    val roots = mutableListOf<NahwTokenDto>()
    for (token in tokens) {
        val head = parent[token.position]
        if (head == null) roots.add(token) else childrenByParent.getOrPut(head) { mutableListOf() }.add(token)
    }

    fun buildNode(token: NahwTokenDto): NahwNode = NahwNode(
        token = token,
        children = childrenByParent[token.position].orEmpty().map(::buildNode),
        crossVerse = crossVerse[token.position],
    )

    return roots.map(::buildNode)
}

private fun crossVerseHead(
    token: NahwTokenDto,
    surahNumber: Int?,
    ayahNumber: Int?,
): NahwHeadRef? {
    val head = token.head_index ?: return null
    val headSurah = token.head_surah_number ?: return null
    val headAyah = token.head_ayah_number ?: return null
    if (head <= 0 || surahNumber == null || ayahNumber == null) return null
    if (headSurah == surahNumber && headAyah == ayahNumber) return null
    return NahwHeadRef(headSurah, headAyah, head)
}
