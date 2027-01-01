package com.meher.jawhar.curriculum

import com.meher.jawhar.data.api.ExerciseAnswerResponseDto
import com.meher.jawhar.data.api.ExerciseItemDto

private const val LEFT_TO_RIGHT_MARK = "\u200E"
private const val MASTERY_TO_PASS = 0.95

data class PracticeState(
    val exercises: List<ExerciseItemDto>,
    val index: Int = 0,
    val selected: String? = null,
    val results: List<ExerciseAnswerResponseDto> = emptyList(),
) {
    val finished: Boolean get() = index >= exercises.size
    val current: ExerciseItemDto? get() = exercises.getOrNull(index)
    val result: ExerciseAnswerResponseDto? get() = results.getOrNull(index)
    val isLast: Boolean get() = index == exercises.lastIndex

    val correctCount: Int get() = results.count { it.correct }
    val xpEarned: Int get() = results.sumOf { it.xp_awarded }
    val unlocked: List<String> get() = results.flatMap { it.unlocked }.distinct()
    val mastery: Double get() = results.lastOrNull()?.mastery ?: 0.0
    val mastered: Boolean get() = results.lastOrNull()?.mastered == true

    fun select(optionId: String): PracticeState = if (result == null) copy(selected = optionId) else this

    fun answered(answer: ExerciseAnswerResponseDto): PracticeState =
        if (answer.exercise_id == current?.id && result == null) copy(results = results + answer) else this

    fun next(): PracticeState = if (result == null) this else copy(index = index + 1, selected = null)
}

fun masteryProgress(mastery: Double, mastered: Boolean): Float =
    if (mastered) 1f else (mastery / MASTERY_TO_PASS).toFloat().coerceIn(0f, 0.99f)

fun leftToRight(text: String): String = LEFT_TO_RIGHT_MARK + text

fun isArabic(text: String): Boolean = text.firstOrNull { it.isLetter() }?.let { it in '\u0600'..'\u06FF' } == true
