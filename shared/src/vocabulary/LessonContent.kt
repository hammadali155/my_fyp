package com.meher.jawhar.vocabulary

import com.meher.jawhar.data.api.LessonDetailResponseDto
import com.meher.jawhar.data.api.VocabularyContentDto
import com.meher.jawhar.data.api.apiJson

private const val TITLE_SEPARATOR = " · "

fun LessonDetailResponseDto.vocabularyContent(): VocabularyContentDto =
    apiJson.decodeFromJsonElement(VocabularyContentDto.serializer(), content)

fun lessonTitle(title: String): Pair<String, String?> {
    val meaning = title.substringBefore(TITLE_SEPARATOR)
    return meaning to title.substringAfter(TITLE_SEPARATOR, "").ifEmpty { null }
}
