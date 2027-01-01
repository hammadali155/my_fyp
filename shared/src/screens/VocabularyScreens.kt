package com.meher.jawhar.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.meher.jawhar.curriculum.isArabic
import com.meher.jawhar.curriculum.leftToRight
import com.meher.jawhar.data.api.LessonDetailResponseDto
import com.meher.jawhar.data.api.QuizQuestionDto
import com.meher.jawhar.data.api.QuizResultItemDto
import com.meher.jawhar.data.api.QuizVerseDto
import com.meher.jawhar.data.api.VocabularyContentDto
import com.meher.jawhar.data.api.VocabularyWordDto
import com.meher.jawhar.design.*
import com.meher.jawhar.vocabulary.lessonTitle

private val GAP = "\u00A0".repeat(8)

private fun times(count: Int) = if (count == 1) "once" else "$count times"

@Composable
fun VocabularyLessonContent(lesson: LessonDetailResponseDto, content: VocabularyContentDto) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val (meaning, word) = lessonTitle(lesson.title)
    val letters = content.root_letters ?: content.root
    HeroCard(color = c.primaryContainer, starColor = c.primary) {
        JText(if (letters == null) "ESSENTIAL WORDS" else "WORD FAMILY", t.labelS, c.onPrimaryContainer)
        if (word != null) JArabic(word, t.arabicWordXL, c.onSurface)
        JText(meaning, t.headlineM, c.onSurface)
        if (letters != null) {
            Row(Modifier.padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                JText("Root", t.bodyM, c.onSurfaceVariant)
                JArabic(letters, t.arabicQuranM, c.onPrimaryContainer)
            }
        }
    }
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
        content.occurrences?.let {
            JStatTile(JI.Quran, it.toString(), "Times used", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
        }
        content.surah_count?.let {
            JStatTile(JI.Bookmark, it.toString(), if (it == 1) "Surah" else "Surahs", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
        }
        content.percent_of_quran?.let {
            JStatTile(JI.Target, "$it%", "Of Quran", c.successContainer, c.success, Modifier.weight(1f))
        }
    }
    SectionTitle("Words to learn")
    content.taught.forEach { WordCard(it) }
}

@Composable
private fun WordCard(word: VocabularyWordDto) {
    val c = Jawhar.colors
    val t = Jawhar.type
    Column(Modifier.fillMaxWidth().padding(bottom = 12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Column(Modifier.weight(1f)) {
                word.gloss?.let { JText(it, t.titleL, c.onSurface) }
                JText(
                    listOfNotNull(word.description, word.count?.let(::times)).joinToString(" · "),
                    t.bodyS,
                    c.onSurfaceVariant,
                )
            }
            JArabic(word.text_uthmani, t.arabicWordL, c.onSurface)
        }
        word.examples.forEach { VocabularyVerse(it, it.word_id) }
    }
}

@Composable
private fun VocabularyVerse(verse: QuizVerseDto, highlightWordId: Int?) {
    val marked = verse.words.indexOfFirst { it.text_uthmani == null || (it.word_id != null && it.word_id == highlightWordId) }
    VerseCard(
        reference = "${verse.surah_number}:${verse.ayah_number}",
        words = verse.words.map { it.text_uthmani ?: GAP },
        highlight = marked,
        translation = verse.translation_en,
    )
}

@Composable
fun VocabularyQuestionContent(question: QuizQuestionDto, picked: String?, onPick: (String) -> Unit) {
    val c = Jawhar.colors
    val t = Jawhar.type
    JText(leftToRight(question.prompt), t.headlineM, c.onSurface)
    val verse = question.verse
    if (verse != null) VocabularyVerse(verse, question.highlight_word_id)
    question.options.forEachIndexed { index, option ->
        JQuizOption(
            option.text,
            listOf("A", "B", "C", "D")[index % 4],
            if (picked == option.id) JQuizState.Selected else JQuizState.Default,
            { onPick(option.id) },
            arabic = isArabic(option.text),
        )
    }
}

@Composable
fun VocabularyResultRow(item: QuizResultItemDto) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val chosen = item.chosen_option_id
    Column(
        Modifier.fillMaxWidth().clip(SquircleShape(24.dp)).background(if (item.correct) c.successContainer else c.errorContainer).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        JText("${item.index}. ${if (item.correct) "Correct" else "Not quite"}", t.titleS, c.onSurface)
        JText(leftToRight(item.explanation), t.bodyL, c.onSurface)
        if (!item.correct && chosen != null) JText(leftToRight("You chose: $chosen"), t.bodyM, c.onSurfaceVariant)
    }
}
