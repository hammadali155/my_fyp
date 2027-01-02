package com.meher.jawhar.screens

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.api.PlacementResultDto
import com.meher.jawhar.data.api.PlacementTestDto
import com.meher.jawhar.data.api.QuizAnswerRequestDto
import com.meher.jawhar.data.api.extractErrorMessage
import com.meher.jawhar.data.api.placementTest
import com.meher.jawhar.data.api.submitPlacement
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import com.meher.jawhar.nav.LocalSession
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

@Composable
fun PlacementScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val session = LocalSession.current
    val scope = rememberCoroutineScope()
    val fromSettings = remember { nav.canGoBack }
    var test by remember { mutableStateOf<PlacementTestDto?>(null) }
    var index by remember { mutableStateOf(0) }
    var answers by remember { mutableStateOf<Map<Int, String>>(emptyMap()) }
    var result by remember { mutableStateOf<PlacementResultDto?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    fun request(fallback: String, block: suspend () -> Unit) {
        if (busy) return
        busy = true
        error = null
        scope.launch {
            try {
                block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                error = extractErrorMessage(e, fallback)
            } finally {
                busy = false
            }
        }
    }

    val placed = result
    val questions = test?.questions.orEmpty()
    when {
        placed != null -> PlacementResultStep(placed) {
            session.learnLevel = null
            if (fromSettings) {
                session.learnSection = 1
                nav.tab(JTab.Learn)
            } else {
                nav.go(Dest.DailyGoal, true)
            }
        }
        questions.isEmpty() -> PlacementIntroStep(busy, error) {
            request("Could not load the placement test. Try again.") { test = api.placementTest() }
        }
        else -> {
            val question = questions[index]
            val picked = answers[question.index]
            val scroll = remember(index) { ScrollState(0) }
            Page(
                onBack = { if (index > 0) index-- else test = null },
                scrollState = scroll,
                overlay = { TopProgress((index + 1).toFloat() / questions.size, "${index + 1} / ${questions.size}") },
                cta = {
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        error?.let { JBanner(JBannerKind.Error, "Not saved", it, floating = true) }
                        val next: () -> Unit = {
                            if (index < questions.lastIndex) index++
                            else request("Your answers are still here. Try again.") {
                                result = api.submitPlacement(answers.map { QuizAnswerRequestDto(it.key, it.value) })
                            }
                        }
                        JButton(
                            when {
                                busy -> "Finding your level..."
                                picked == null -> "I don't know"
                                index < questions.lastIndex -> "Next"
                                else -> "See my level"
                            },
                            next,
                            style = if (picked == null) JButtonStyle.Tonal else JButtonStyle.Filled,
                            enabled = !busy,
                        )
                    }
                },
            ) {
                VocabularyQuestionContent(question, picked) { answers = answers + (question.index to it) }
            }
        }
    }
}

@Composable
internal fun PlacementIntroStep(loading: Boolean = false, error: String? = null, onStart: () -> Unit) {
    val nav = LocalNav.current
    val c = Jawhar.colors
    Page(
        cta = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                error?.let { JBanner(JBannerKind.Error, "Test not loaded", it, floating = true) }
                JButton(if (loading) "Loading..." else "Start the test", onStart, enabled = !loading)
                JButton("Skip, start from the beginning", { nav.reset(Dest.Home) }, style = JButtonStyle.Text)
            }
        },
    ) {
        Box(
            Modifier.fillMaxWidth().height(160.dp).clip(SquircleShape(48.dp)).background(c.primaryContainer)
                .starOrnaments(c.primary, StarSpec(80.dp, 60.dp, 260.dp, 0.3f), StarSpec(320.dp, 20.dp, 200.dp, 0.22f)),
            contentAlignment = Alignment.Center,
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                listOf(JI.Cards, JI.Tree, JI.Layers).forEach { ic ->
                    Box(Modifier.size(72.dp).clip(CircleShape).background(c.bgSurface), contentAlignment = Alignment.Center) {
                        JIcon(ic, size = 32.dp, tint = c.primary)
                    }
                }
            }
        }
        BigTitle("Find your starting point", "20 short questions, from very common Quran words to rarer ones.")
        JListItem("Words", subtitle = "What common Quran words mean", icon = JI.Cards, trailing = null)
        JListItem("Ayat", subtitle = "Choosing the word that completes an ayah", icon = JI.Quran, trailing = null)
        JListItem("Roots", subtitle = "Seeing which words belong together", icon = JI.Tree, trailing = null)
        JText("If you do not know an answer, say so. Guessing can place you too high.", Jawhar.type.labelM, c.onSurfaceSubtle, Modifier.fillMaxWidth(), TextAlign.Center)
    }
}

private fun skillName(type: String) = when (type) {
    "meaning" -> "Meaning in an ayah"
    "word" -> "Finding the word"
    "fill_blank" -> "Completing an ayah"
    else -> "Word roots"
}

@Composable
internal fun PlacementResultStep(result: PlacementResultDto, onBuild: () -> Unit) {
    val c = Jawhar.colors
    val t = Jawhar.type
    var reviewing by remember { mutableStateOf(false) }
    Page(back = false, cta = { JButton("Start learning", onBuild) }) {
        HeroCard(stars = listOf(StarSpec(330.dp, 20.dp, 240.dp, 0.28f), StarSpec(300.dp, 150.dp, 160.dp, 0.2f))) {
            JText("YOUR LEVEL", t.labelS, c.accent)
            JText(result.placed_level.replaceFirstChar { it.uppercase() }, t.headlineL, c.onPrimary)
            Spacer(Modifier.height(8.dp))
            JText("${result.correct} of ${result.total} correct. Your vocabulary lessons start here.", t.bodyM, c.onPrimary.copy(alpha = 0.82f), Modifier.padding(end = 70.dp))
        }
        SectionTitle("How you did")
        result.skills.forEach { skill ->
            JCard(Modifier.fillMaxWidth(), radius = 26.dp) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    JText(skillName(skill.type), t.titleS, c.onSurface, Modifier.weight(1f))
                    JText("${skill.correct} / ${skill.total}", t.labelL, c.onSurfaceVariant)
                }
                Spacer(Modifier.height(12.dp))
                JProgressBar(skill.correct.toFloat() / skill.total.coerceAtLeast(1), track = c.bgSurfaceHigh)
            }
        }
        SectionTitle("Answers", if (reviewing) "Hide" else "Review answers") { reviewing = !reviewing }
        if (reviewing) result.results.forEach { VocabularyResultRow(it) }
    }
}

@Composable
fun DailyGoalScreen() {
    val nav = LocalNav.current
    val onboarding = remember { nav.currentArg == true || !nav.canGoBack }
    val c = Jawhar.colors
    val goals = listOf(Triple("5", "Casual", "A few cards a day"), Triple("10", "Regular", "Steady, one short lesson"), Triple("15", "Serious", "A lesson and a review"), Triple("25", "Intense", "Fastest progress"))
    val currentMinutes = com.meher.jawhar.data.AppState.dailyGoalMinutes
    var picked by remember {
        mutableStateOf(goals.indexOfFirst { it.first.toIntOrNull() == currentMinutes }.takeIf { it >= 0 } ?: 1)
    }
    Page(cta = {
        JButton("Continue", {
            com.meher.jawhar.data.AppState.updateDailyGoalMinutes(goals[picked].first.toInt())
            if (onboarding) nav.reset(Dest.Home) else nav.back()
        })
    }) {
        BigTitle("Set a daily goal", "How much time can you give Arabic each day?")
        goals.forEachIndexed { i, (m, t, sub) ->
            val on = picked == i
            Row(
                Modifier.fillMaxWidth().clip(SquircleShape(28.dp)).background(if (on) c.primaryContainer else c.bgSurfaceVariant).tappable { picked = i }.padding(horizontal = 20.dp, vertical = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    JText(m, Jawhar.type.headlineM, if (on) c.onPrimaryContainer else c.onSurface)
                    JText("min", Jawhar.type.labelM, c.onSurfaceVariant)
                }
                Column(Modifier.weight(1f)) {
                    JText(t, Jawhar.type.titleM, c.onSurface)
                    JText(sub, Jawhar.type.bodyS, c.onSurfaceVariant)
                }
                Box(Modifier.size(28.dp).clip(CircleShape).background(if (on) c.primary else c.bgSurfaceHigh), contentAlignment = Alignment.Center) {
                    if (on) JIcon(JI.Check, size = 16.dp, tint = c.onPrimary, strokeWidth = 2.2.dp)
                }
            }
        }
        JText("You can change this anytime in Settings", Jawhar.type.bodyM, c.onSurfaceSubtle, Modifier.fillMaxWidth(), TextAlign.Center)
    }
}

@Composable
fun NotificationPermissionScreen() {
    NotificationPermissionScreenInApp()
}

@Composable
fun NotificationPermissionScreenInApp() {
    val nav = LocalNav.current
    val c = Jawhar.colors
    Page(
        back = false,
        cta = {
            JButton("Continue", { nav.reset(Dest.Home) })
        },
    ) {
        Box(Modifier.fillMaxWidth().padding(top = 40.dp), contentAlignment = Alignment.Center) {
            Box(Modifier.size(300.dp).starOrnaments(c.accent, StarSpec(150.dp, 150.dp, 300.dp, 0.3f)), contentAlignment = Alignment.Center) {
                Box(Modifier.size(184.dp).clip(CircleShape).background(c.primaryContainer), contentAlignment = Alignment.Center) {
                    JIcon(JI.Bell, size = 80.dp, tint = c.primary, strokeWidth = 1.6.dp)
                }
            }
        }
        BigTitle("Gentle reminders", "Jawhar keeps a short nudge inside the app. No device permission needed.", center = true)
        JListItem("Remind me at", icon = JI.Clock, trailing = {
            JText("8:00 PM", Jawhar.type.labelL, c.onSurfaceVariant)
        })
        JInfoCard("In-app only", "Badge unlocks and reminders appear in the bell on Home. Nothing is sent to your device.", icon = JI.Bell)
    }
}
