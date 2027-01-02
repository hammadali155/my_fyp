package com.meher.jawhar.screens

import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.meher.jawhar.curriculum.PracticeState
import com.meher.jawhar.curriculum.isArabic
import com.meher.jawhar.curriculum.leftToRight
import com.meher.jawhar.curriculum.masteryProgress
import com.meher.jawhar.data.AppState
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.api.ApiClient
import com.meher.jawhar.data.api.ConceptCardDto
import com.meher.jawhar.data.api.CurriculumVerseDto
import com.meher.jawhar.data.api.curriculumAnswer
import com.meher.jawhar.data.api.curriculumConcept
import com.meher.jawhar.data.api.curriculumGoal
import com.meher.jawhar.data.api.curriculumPractice
import com.meher.jawhar.data.api.extractErrorMessage
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

internal const val FIRST_GOAL_SURAH = 112
private const val DRAFT_NOTE = "An Arabic teacher has not checked this lesson yet. It is shown for review only."

private class Loaded<T>(val value: T?, val error: String?, val retry: () -> Unit)

@Composable
private fun <T> rememberLoaded(key: Any?, fallback: String, load: suspend (ApiClient) -> T): Loaded<T> {
    val api = LocalApi.current
    var value by remember(key) { mutableStateOf<T?>(null) }
    var error by remember(key) { mutableStateOf<String?>(null) }
    var attempt by remember(key) { mutableStateOf(0) }
    LaunchedEffect(key, attempt) {
        error = null
        try {
            value = load(api)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = extractErrorMessage(e, fallback)
        }
    }
    return Loaded(value, error) { attempt++ }
}

@Composable
private fun LoadingOrError(state: Loaded<*>) {
    val c = Jawhar.colors
    if (state.error == null) {
        repeat(4) { JSkeleton(Modifier.fillMaxWidth().height(84.dp), radius = 26.dp) }
    } else {
        JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load this", state.error)
        JButton("Try again", state.retry, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
    }
}

@Composable
private fun MasteryRow(mastery: Double, mastered: Boolean) {
    val c = Jawhar.colors
    val progress = masteryProgress(mastery, mastered)
    Row(
        Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        JProgressBar(progress, Modifier.weight(1f), fill = if (mastered) c.success else c.primary)
        JText(if (mastered) "Mastered" else "${(progress * 100).toInt()}%", Jawhar.type.labelM, c.onSurfaceVariant)
    }
}

@Composable
private fun VerseCard(verse: CurriculumVerseDto, highlightWordId: Int?, showTranslation: Boolean = true) {
    VerseCard(
        reference = "${verse.surah_number}:${verse.ayah_number}",
        words = verse.words.map { it.text_uthmani },
        highlight = verse.words.indexOfFirst { it.word_id == highlightWordId },
        translation = if (showTranslation) verse.translation_en else null,
    )
}

@Composable
internal fun VerseCard(reference: String, words: List<String>, highlight: Int, translation: String?) {
    val c = Jawhar.colors
    val t = Jawhar.type
    JCard(Modifier.fillMaxWidth(), padding = 18.dp) {
        JText(reference, t.labelM, c.onSurfaceSubtle)
        AyahWords(
            words,
            highlight = if (highlight >= 0) listOf(highlight) else emptyList(),
            highlightColor = c.accentContainer,
        )
        if (translation != null) JText(translation, t.bodyM, c.onSurfaceVariant, Modifier.padding(top = 12.dp))
    }
}

@Composable
private fun ConceptRow(concept: ConceptCardDto, onClick: () -> Unit) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val locked = concept.status == "locked"
    val mastered = concept.status == "mastered"
    val base = Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant)
    Row(
        (if (locked) base else base.tappable(onClick = onClick)).padding(16.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Box(
            Modifier.size(44.dp).clip(CircleShape).background(
                when {
                    mastered -> c.successContainer
                    locked -> c.bgSurfaceHigh
                    else -> c.primaryContainer
                },
            ),
            contentAlignment = Alignment.Center,
        ) {
            JIcon(
                when {
                    mastered -> JI.Check
                    locked -> JI.Lock
                    else -> JI.Play
                },
                size = 20.dp,
                tint = when {
                    mastered -> c.success
                    locked -> c.onSurfaceSubtle
                    else -> c.onPrimaryContainer
                },
            )
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            JText(concept.title, t.titleM, if (locked) c.onSurfaceVariant else c.onSurface)
            JArabic(concept.title_ar, t.arabicLabel, c.onSurfaceVariant)
            if (locked) JText("Master the earlier concepts first", t.bodyS, c.onSurfaceSubtle)
            else if (concept.attempts > 0) MasteryRow(concept.mastery, mastered)
            else JText(concept.summary, t.bodyS, c.onSurfaceVariant)
        }
    }
}

@Composable
fun GrammarPath() {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val t = Jawhar.type
    if (!AppState.isLoggedIn()) {
        JCenterState(JI.Lock, c.primaryContainer, c.onPrimaryContainer, "Log in to start learning", "Your grammar progress is saved to your account.")
        JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.fillMaxWidth())
        return
    }
    val state = rememberLoaded(FIRST_GOAL_SURAH, "Could not load the grammar lessons.") { it.curriculumGoal(FIRST_GOAL_SURAH) }
    val goal = state.value
    if (goal == null) {
        LoadingOrError(state)
        return
    }
    HeroCard {
        JText("YOUR GOAL", t.labelS, c.accent)
        JText("Understand Surah ${goal.name_transliteration}", t.headlineM, c.onPrimary, Modifier.padding(top = 4.dp, end = 60.dp))
        JText("${goal.mastered} of ${goal.total} concepts mastered", t.bodyM, c.onPrimary.copy(alpha = 0.82f), Modifier.padding(top = 8.dp, bottom = 12.dp))
        JProgressBar(goal.mastered.toFloat() / goal.total.coerceAtLeast(1), track = c.onPrimary.copy(alpha = 0.2f), fill = c.accent)
        Row(Modifier.padding(top = 16.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            goal.next_concept?.let { next ->
                JButton("Continue", { nav.go(Dest.Concept, next) }, Modifier.width(130.dp), JButtonStyle.Accent, height = 44.dp)
            }
            JButton("Read surah", { nav.go(Dest.SurahGoal, goal.surah_number) }, Modifier.width(150.dp), JButtonStyle.Tonal, height = 44.dp)
        }
    }
    if (goal.concepts.any { it.review_status == "draft" }) JInfoCard("Draft lessons", DRAFT_NOTE)
    SectionTitle("Concepts")
    goal.concepts.forEach { concept -> ConceptRow(concept) { nav.go(Dest.Concept, concept.slug) } }
}

@Composable
fun ConceptScreen() {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val slug = remember { (nav.currentArg as? String).orEmpty() }
    val state = rememberLoaded(slug, "Could not load this concept.") { it.curriculumConcept(slug) }
    val concept = state.value
    Page(
        title = "Grammar",
        cta = if (concept == null) null else ({
            JButton(if (concept.status == "mastered") "Practise again" else "Practise", { nav.go(Dest.ConceptPractice, slug) })
        }),
    ) {
        if (concept == null) {
            LoadingOrError(state)
        } else {
            HeroCard(color = c.primaryContainer, starColor = c.primary) {
                JArabic(concept.title_ar, t.arabicHeading, c.onPrimaryContainer)
                JText(concept.title, t.headlineM, c.onSurface)
                JText(concept.summary, t.bodyM, c.onSurfaceVariant, Modifier.padding(top = 6.dp))
            }
            if (concept.review_status == "draft") JInfoCard("Draft, awaiting teacher review", DRAFT_NOTE)
            if (concept.attempts > 0) MasteryRow(concept.mastery, concept.status == "mastered")
            SectionTitle("The rule")
            concept.rule.forEach { section ->
                JCard(Modifier.fillMaxWidth(), padding = 18.dp) {
                    JText(section.heading, t.titleM, c.onSurface)
                    JText(section.body, t.bodyM, c.onSurfaceVariant, Modifier.padding(top = 4.dp))
                }
            }
            SectionTitle("See it in the Quran")
            concept.worked_examples.forEach { example ->
                VerseCard(example.verse, example.word_id)
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = 6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    JText(example.note, t.bodyM, c.onSurface, Modifier.weight(1f))
                    JArabic(example.word_text, t.arabicTitle, c.onAccentContainer)
                }
            }
        }
    }
}

@Composable
fun ConceptPracticeScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val scope = rememberCoroutineScope()
    val slug = remember { (nav.currentArg as? String).orEmpty() }
    var round by remember { mutableStateOf(0) }
    val loaded = rememberLoaded(slug to round, "Could not load the exercises.") { PracticeState(it.curriculumPractice(slug).exercises) }
    var state by remember(slug, round) { mutableStateOf<PracticeState?>(null) }
    var sending by remember { mutableStateOf(false) }
    var sendError by remember { mutableStateOf<String?>(null) }
    val practice = state ?: loaded.value

    if (practice == null) {
        Page(title = "Practice", backIcon = JI.Close) { LoadingOrError(loaded) }
        return
    }
    if (practice.finished) {
        PracticeSummary(practice, onAgain = { round++ })
        return
    }

    fun check() {
        val exercise = practice.current ?: return
        val option = practice.selected ?: return
        if (sending) return
        sending = true
        sendError = null
        scope.launch {
            try {
                state = practice.answered(api.curriculumAnswer(exercise.id, option))
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                sendError = extractErrorMessage(e, "Could not check your answer. Try again.")
            } finally {
                sending = false
            }
        }
    }

    PracticeQuestion(
        practice = practice,
        sending = sending,
        error = sendError,
        onSelect = { if (!sending) state = practice.select(it) },
        onCheck = ::check,
        onNext = { state = practice.next() },
    )
}

@Composable
private fun PracticeQuestion(
    practice: PracticeState,
    sending: Boolean,
    error: String?,
    onSelect: (String) -> Unit,
    onCheck: () -> Unit,
    onNext: () -> Unit,
) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val exercise = practice.current ?: return
    val result = practice.result
    val scroll = remember(practice.index) { ScrollState(0) }
    Page(
        backIcon = JI.Close,
        scrollState = scroll,
        overlay = { TopProgress((practice.index + 1f) / practice.exercises.size, "${practice.index + 1} / ${practice.exercises.size}") },
        cta = {
            if (result == null) {
                JButton(if (sending) "Checking..." else "Check", onCheck, enabled = practice.selected != null && !sending)
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    JBanner(
                        if (result.correct) JBannerKind.Success else JBannerKind.Error,
                        if (result.correct) "Correct" else "Not quite",
                        leftToRight(result.explanation),
                        floating = true,
                    )
                    JButton(if (practice.isLast) "See results" else "Next", onNext)
                }
            }
        },
    ) {
        JText(leftToRight(exercise.prompt), t.headlineM, c.onSurface)
        VerseCard(exercise.verse, exercise.highlight_word_id, showTranslation = result != null)
        exercise.options.forEachIndexed { index, option ->
            JQuizOption(
                option.text,
                listOf("A", "B", "C", "D")[index % 4],
                when {
                    result != null && option.id == result.correct_option_id -> JQuizState.Correct
                    result != null && option.id == practice.selected -> JQuizState.Incorrect
                    result == null && option.id == practice.selected -> JQuizState.Selected
                    else -> JQuizState.Default
                },
                { onSelect(option.id) },
                arabic = isArabic(option.text),
            )
        }
        if (error != null) JBanner(JBannerKind.Error, "Not checked", error)
        if (result != null) {
            MasteryRow(result.mastery, result.mastered)
            Spacer(Modifier.height(90.dp))
        }
    }
}

@Composable
private fun PracticeSummary(practice: PracticeState, onAgain: () -> Unit) {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val next = practice.unlocked.firstOrNull()
    Page(
        back = false,
        cta = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                if (next != null) {
                    JButton("Next concept", {
                        nav.back()
                        nav.back()
                        nav.go(Dest.Concept, next)
                    })
                } else if (!practice.mastered) {
                    JButton("Practise again", onAgain)
                }
                JButton("Back to path", { nav.tab(JTab.Learn) }, style = JButtonStyle.Neutral)
            }
        },
    ) {
        JCenterState(
            if (practice.mastered) JI.Trophy else JI.Target,
            if (practice.mastered) c.successContainer else c.primaryContainer,
            if (practice.mastered) c.success else c.onPrimaryContainer,
            if (practice.mastered) "Concept mastered" else "Good practice",
            if (practice.mastered) "You know this one well." else "Keep practising until the bar is full.",
        )
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            JStatTile(JI.Check, "${practice.correctCount}/${practice.exercises.size}", "Correct", c.successContainer, c.success, Modifier.weight(1f))
            JStatTile(JI.Bolt, "+${practice.xpEarned}", "XP earned", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
        }
        MasteryRow(practice.mastery, practice.mastered)
    }
}

@Composable
fun SurahGoalScreen() {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val surah = remember { nav.currentArg as? Int ?: FIRST_GOAL_SURAH }
    val state = rememberLoaded(surah, "Could not load this surah.") { it.curriculumGoal(surah) }
    val goal = state.value
    Page(title = goal?.name_transliteration ?: "Surah goal") {
        if (goal == null) {
            LoadingOrError(state)
        } else {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                JArabic(goal.name_arabic, t.arabicHeading, c.onSurface)
                JText("${goal.mastered} of ${goal.total} concepts mastered", t.bodyM, c.onSurfaceVariant)
            }
            goal.verses.forEach { VerseCard(it, null) }
            SectionTitle("What you need to know")
            goal.concepts.forEach { concept -> ConceptRow(concept) { nav.go(Dest.Concept, concept.slug) } }
        }
    }
}
