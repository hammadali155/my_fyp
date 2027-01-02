package com.meher.jawhar.screens

import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.AppState
import com.meher.jawhar.data.api.LessonCardDto
import com.meher.jawhar.data.api.SurahGoalResponseDto
import com.meher.jawhar.data.api.curriculumGoal
import com.meher.jawhar.data.api.LessonCompleteResponseDto
import com.meher.jawhar.data.api.LessonDetailResponseDto
import com.meher.jawhar.data.api.PathPlanResponseDto
import com.meher.jawhar.data.api.QuizAnswerRequestDto
import com.meher.jawhar.data.api.QuizStartResponseDto
import com.meher.jawhar.data.api.QuizSubmitResponseDto
import com.meher.jawhar.data.api.me
import com.meher.jawhar.data.api.NahwParseResponseDto
import com.meher.jawhar.data.api.dailyChallenge
import com.meher.jawhar.data.api.extractErrorMessage
import com.meher.jawhar.data.api.completeDailyChallenge
import com.meher.jawhar.data.api.nahwVerse
import com.meher.jawhar.data.api.pathComplete
import com.meher.jawhar.data.api.pathLesson
import com.meher.jawhar.data.api.pathPlan
import com.meher.jawhar.data.api.pathStartQuiz
import com.meher.jawhar.data.api.pathSubmitQuiz
import com.meher.jawhar.data.api.srsDue
import com.meher.jawhar.data.api.notifications
import com.meher.jawhar.data.api.markNotificationRead
import com.meher.jawhar.data.api.deleteNotification
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.JNav
import com.meher.jawhar.nav.LocalNav
import com.meher.jawhar.nav.LocalSession
import com.meher.jawhar.vocabulary.lessonTitle
import com.meher.jawhar.vocabulary.vocabularyContent

fun Throwable.isAuthError(): Boolean =
    message?.contains("401") == true || message?.contains("Unauthorized") == true

@Composable
fun HomeScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val top = LocalTopInset.current

    if (!AppState.isAuthenticated()) {
        LaunchedEffect(Unit) {
            nav.reset(Dest.GetStarted)
        }
        Box(Modifier.fillMaxSize())
        return
    }

    val isLoggedIn = AppState.isLoggedIn()
    var userName by remember { mutableStateOf(if (isLoggedIn) "there" else "Guest") }
    var streak by remember { mutableStateOf(0) }
    var xp by remember { mutableStateOf(0) }
    var dueCount by remember { mutableStateOf(0) }
    var newCount by remember { mutableStateOf(0) }
    var apiFailed by remember { mutableStateOf(false) }
    var apiErrorMsg by remember { mutableStateOf<String?>(null) }
    var isAuthFailure by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }
    var plan by remember { mutableStateOf<com.meher.jawhar.data.api.PathPlanResponseDto?>(null) }
    var challenge by remember { mutableStateOf<com.meher.jawhar.data.api.DailyChallengeResponseDto?>(null) }
    var challengeAvailable by remember { mutableStateOf(false) }
    var grammar by remember { mutableStateOf<SurahGoalResponseDto?>(null) }
    var showInbox by remember { mutableStateOf(false) }

    LaunchedEffect(isLoggedIn, retryTick) {
        plan = null
        challenge = null
        challengeAvailable = false
        if (!isLoggedIn) {
            userName = "Guest"
            apiFailed = false
            apiErrorMsg = null
            isAuthFailure = false
            return@LaunchedEffect
        }
        try {
            val user = api.me()
            userName = user.name.split(" ").first()
            streak = user.streak_days
            xp = user.xp
            val due = api.srsDue()
            dueCount = due.size
            newCount = due.count { it.new_card }
            apiFailed = false
            apiErrorMsg = null
            isAuthFailure = false
        } catch (e: Exception) {
            apiFailed = true
            isAuthFailure = e.isAuthError()
            apiErrorMsg = if (isAuthFailure) "Please log in to view your progress." else null
        }
        try {
            plan = api.pathPlan()
        } catch (e: Exception) {
        }
        try {
            grammar = api.curriculumGoal(FIRST_GOAL_SURAH)
        } catch (e: Exception) {
        }
        try {
            challenge = api.dailyChallenge()
            challengeAvailable = true
        } catch (e: Exception) {
        }
    }

    Page(
        back = false,
        tab = JTab.Home,
        right = JI.Bell,
        onRight = { showInbox = true },
        overlay = {
            if (isLoggedIn) {
                val shape = CapsuleShape
                Row(
                    Modifier
                        .align(Alignment.TopStart)
                        .padding(top = top + 8.dp, start = 16.dp)
                        .height(48.dp)
                        .jawharGlass(
                            shape = shape,
                            tintColor = c.bgSurface,
                            fallbackAlpha = 0.92f,
                            shadowElevation = 14.dp,
                        )
                        .padding(horizontal = 16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    JIcon(JI.Flame, size = 22.dp, tint = c.onAccentContainer)
                    JText("$streak days", t.labelL, c.onSurface)
                }
            }
            if (showInbox) {
                NotificationInboxSheet(onDismiss = { showInbox = false })
            }
        },
    ) {
        if (apiFailed) {
            Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load your progress", apiErrorMsg ?: "Jawhar couldn't reach the server. Check your connection and try again.")
                if (isAuthFailure) {
                    JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), height = 44.dp)
                }
                JButton("Try again", { apiFailed = false; retryTick++ }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        } else {
            Column {
            JText("As-salamu alaykum,", t.bodyL, c.onSurfaceVariant)
            JText(userName, t.headlineL, c.onSurface)
        }
        if (!isLoggedIn) {
            HeroCard(Modifier.fillMaxWidth(), stars = listOf(StarSpec(330.dp, 20.dp, 250.dp, 0.26f), StarSpec(300.dp, 190.dp, 170.dp, 0.18f))) {
                JText("GUEST MODE", t.labelS, c.accent)
                JText("Explore Quran, Sarf & Nahw freely", t.headlineM, c.onPrimary, Modifier.padding(top = 4.dp, end = 60.dp))
                JText("Log in to save streaks, XP, and flashcards.", t.bodyM, c.onPrimary.copy(alpha = 0.82f), Modifier.padding(top = 8.dp))
                Row(Modifier.padding(top = 16.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.width(120.dp), JButtonStyle.Accent, height = 44.dp)
                    JButton("Sign up", { nav.go(Dest.SignUp) }, Modifier.width(120.dp), JButtonStyle.Tonal, height = 44.dp)
                }
            }
        } else {
            HeroCard(Modifier.fillMaxWidth(), stars = listOf(StarSpec(330.dp, 20.dp, 250.dp, 0.26f), StarSpec(300.dp, 190.dp, 170.dp, 0.18f))) {
                JText("TODAY'S REVIEW", t.labelS, c.accent)
                JText("$dueCount cards to review today", t.headlineM, c.onPrimary, Modifier.padding(top = 4.dp, end = 80.dp))
                JText("$newCount new words in queue", t.bodyM, c.onPrimary.copy(alpha = 0.82f), Modifier.padding(top = 8.dp))
                JButton("Start session", { nav.go(Dest.FlashFront) }, Modifier.padding(top = 16.dp).width(150.dp), JButtonStyle.Accent, height = 44.dp)
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                JStatTile(JI.Flame, streak.toString(), "Day streak", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
                JStatTile(JI.Bolt, xp.toString(), "Total XP", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
                JStatTile(JI.Cards, dueCount.toString(), "Due today", c.infoContainer, c.info, Modifier.weight(1f))
            }
        }
        val currentPlan = plan
        val nextLesson = currentPlan?.let { p -> p.lessons.firstOrNull { it.id == p.next_lesson_id } }
        val percent = currentPlan?.let { p -> if (p.counts.total > 0) (p.counts.completed * 100 / p.counts.total) else 0 }
        Row(
            Modifier.fillMaxWidth().clip(SquircleShape(30.dp)).background(c.bgSurfaceVariant).tappable {
                val lessonId = currentPlan?.next_lesson_id
                if (lessonId != null) nav.go(Dest.Lesson, lessonId) else nav.go(Dest.Learn)
            }.padding(20.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Box(Modifier.size(56.dp).clip(CircleShape).background(c.accent), contentAlignment = Alignment.Center) { JIcon(JI.Play, size = 28.dp, tint = c.onAccent, filled = true) }
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                JText("CONTINUE VOCABULARY", t.labelS, c.onSurfaceSubtle)
                JText(
                    nextLesson?.let { lessonTitle(it.title).first }
                        ?: if (currentPlan != null) "You're all caught up" else "Continue learning",
                    t.titleM,
                    c.onSurface,
                )
                nextLesson?.let { lessonTitle(it.title).second }?.let { JArabic(it, t.arabicQuranM, c.onSurface) }
                val moduleLabel = listOfNotNull(nextLesson?.module, nextLesson?.level).joinToString(" · ")
                if (moduleLabel.isNotEmpty()) JText(moduleLabel, t.bodyS, c.onSurfaceVariant)
                if (percent != null) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        JProgressBar(percent / 100f, Modifier.weight(1f), height = 6.dp)
                        JText("$percent%", t.labelM, c.onSurfaceVariant)
                    }
                } else if (currentPlan != null) {
                    JText("${currentPlan.counts.completed}/${currentPlan.counts.total} lessons", t.bodyS, c.onSurfaceVariant)
                }
            }
        }
        grammar?.let { goal ->
            val next = goal.concepts.firstOrNull { it.slug == goal.next_concept }
            Row(
                Modifier.fillMaxWidth().clip(SquircleShape(30.dp)).background(c.bgSurfaceVariant).tappable {
                    if (next != null) nav.go(Dest.Concept, next.slug) else nav.go(Dest.SurahGoal, goal.surah_number)
                }.padding(20.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Box(Modifier.size(56.dp).clip(CircleShape).background(c.primary), contentAlignment = Alignment.Center) { JIcon(JI.Layers, size = 28.dp, tint = c.onPrimary) }
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    JText("CONTINUE GRAMMAR", t.labelS, c.onSurfaceSubtle)
                    JText(next?.title ?: "All concepts mastered", t.titleM, c.onSurface)
                    JText("Understand Surah ${goal.name_transliteration} \u00b7 ${goal.mastered} of ${goal.total}", t.bodyS, c.onSurfaceVariant)
                    JProgressBar(goal.mastered.toFloat() / goal.total.coerceAtLeast(1), Modifier.fillMaxWidth(), height = 6.dp)
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            listOf(Triple("Sarf Engine", JI.Tree, Dest.Sarf), Triple("Nahw Parser", JI.Layers, Dest.NahwInput), Triple("Vocabulary", JI.Cards, Dest.Vocab)).forEach { (label, ic, dest) ->
                Column(
                    Modifier.weight(1f).clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).tappable { nav.go(dest) }.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                ) {
                    Box(Modifier.size(40.dp).clip(CircleShape).background(c.primaryContainer), contentAlignment = Alignment.Center) { JIcon(ic, size = 22.dp, tint = c.onPrimaryContainer) }
                    JText(label, t.titleS, c.onSurface)
                }
            }
        }
        Column(
            Modifier.fillMaxWidth().clip(SquircleShape(30.dp)).background(c.accentContainer).tappable { nav.go(Dest.DailyChallenge) }.padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            JText("DAILY CHALLENGE", t.labelS, c.onAccentContainer)
            val today = challenge
            JText(
                when {
                    today != null -> today.prompt
                    !isLoggedIn -> "Log in for today's challenge"
                    challengeAvailable -> "Today's challenge is unavailable"
                    else -> "Daily challenge"
                },
                t.titleM,
                c.onSurface,
            )
            when {
                today != null -> JText(today.word_text, t.labelL, c.onAccentContainer)
                !challengeAvailable && isLoggedIn -> JText("Check back in a moment", t.bodyS, c.onAccentContainer)
            }
        }
        }
    }
}



@OptIn(ExperimentalLayoutApi::class)
@Composable
fun LearnPathScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type

    if (!AppState.isAuthenticated()) {
        Page(back = false, tab = JTab.Learn) {
            JCenterState(JI.Bookmark, c.primaryContainer, c.onPrimaryContainer, "Log in to see your path", "Your learning path, progress, and quizzes are saved to your account.")
            JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.fillMaxWidth())
        }
        return
    }

    val session = LocalSession.current
    Page(back = false, tab = JTab.Learn) {
        JText("Your path", t.headlineL, c.onSurface)
        JSegmented(listOf("Grammar", "Vocabulary roots"), session.learnSection, { session.learnSection = it })
        if (session.learnSection == 0) GrammarPath() else VocabularyPath()
    }
}

@Composable
private fun VocabularyPath() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    var plan by remember { mutableStateOf<PathPlanResponseDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var retry by remember { mutableStateOf(0) }

    val session = LocalSession.current
    LaunchedEffect(retry, session.learnLevel) {
        loading = true
        error = null
        try {
            plan = api.pathPlan(session.learnLevel)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "Could not load your learning path"
        } finally {
            loading = false
        }
    }

    val levels = plan?.levels.orEmpty()
    if (levels.size > 1) {
        JSegmented(
            levels.map { level -> level.replaceFirstChar { it.uppercase() } },
            levels.indexOf(session.learnLevel ?: levels.last()).coerceAtLeast(0),
            { session.learnLevel = levels[it] },
        )
    }
    when {
        loading -> repeat(4) { JSkeleton(Modifier.fillMaxWidth().height(72.dp), radius = 24.dp) }
        error != null -> {
            JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load your path", error ?: "Check your connection and try again.")
            JButton("Try again", { retry++ }, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
        }
        plan != null -> {
            val p = plan!!
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                JStatTile(JI.Check, p.counts.completed.toString(), "Completed", c.successContainer, c.success, Modifier.weight(1f))
                JStatTile(JI.Play, p.counts.available.toString(), "Available", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
                JStatTile(JI.Lock, p.counts.locked.toString(), "Locked", c.bgSurfaceVariant, c.onSurfaceVariant, Modifier.weight(1f))
            }
            p.next_lesson_id?.let { nextId ->
                val next = p.lessons.firstOrNull { it.id == nextId }
                if (next != null) {
                    HeroCard(color = c.accentContainer, starColor = c.accent, stars = listOf(StarSpec(330.dp, 20.dp, 220.dp, 0.28f))) {
                        JText("NEXT LESSON", t.labelS, c.onAccentContainer)
                        val (meaning, word) = lessonTitle(next.title)
                        JText(meaning, t.headlineM, c.onSurface)
                        if (word != null) JArabic(word, t.arabicQuranL, c.onAccentContainer)
                        JText("Lesson ${next.sequence} · ${next.est_minutes} min", t.bodyM, c.onSurfaceVariant, Modifier.padding(top = 4.dp))
                        JButton("Continue", { nav.go(Dest.Lesson, next.id) }, Modifier.padding(top = 16.dp).width(140.dp), JButtonStyle.Accent, height = 44.dp)
                    }
                }
            }
            SectionTitle("Lessons")
            p.lessons.forEach { lesson ->
                val locked = lesson.status == "locked"
                val statusLabel = when (lesson.status) {
                    "completed" -> "Completed"
                    "in_progress" -> "In progress"
                    "available" -> "Available"
                    else -> "Locked"
                }
                Row(
                    Modifier.fillMaxWidth().clip(SquircleShape(24.dp)).background(c.bgSurfaceVariant)
                        .then(if (!locked) Modifier.tappable { nav.go(Dest.Lesson, lesson.id) } else Modifier)
                        .padding(horizontal = 20.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(
                        Modifier.size(40.dp).clip(CircleShape).background(
                            when (lesson.status) {
                                "completed" -> c.successContainer
                                "in_progress", "available" -> c.primaryContainer
                                else -> c.bgSurface
                            }
                        ),
                        contentAlignment = Alignment.Center,
                    ) {
                        JIcon(
                            when (lesson.status) {
                                "completed" -> JI.Check
                                "locked" -> JI.Lock
                                else -> JI.Play
                            },
                            size = 20.dp,
                            tint = when (lesson.status) {
                                "completed" -> c.success
                                "locked" -> c.onSurfaceSubtle
                                else -> c.onPrimaryContainer
                            },
                        )
                    }
                    val (meaning, word) = lessonTitle(lesson.title)
                    Column(Modifier.weight(1f)) {
                        JText(meaning, t.titleM, if (locked) c.onSurfaceVariant else c.onSurface)
                        JText("Lesson ${lesson.sequence} · $statusLabel", t.bodyS, c.onSurfaceVariant)
                    }
                    if (word != null) JArabic(word, t.arabicQuranM, if (locked) c.onSurfaceVariant else c.onSurface)
                }
            }
        }
    }
}

@Composable
private fun SaveButton(label: String, savingLabel: String, saving: Boolean, error: String?, onClick: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (saving) {
            JBanner(JBannerKind.Info, savingLabel, "This can take a few seconds.", floating = true)
        } else if (error != null) {
            JBanner(JBannerKind.Error, "Something went wrong", error, floating = true)
        }
        JButton(if (saving) "Please wait..." else if (error != null) "Try again" else label, onClick, enabled = !saving)
    }
}

@Composable
fun LessonScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val lessonId = remember { nav.currentArg as? Int }
    val scope = rememberCoroutineScope()

    var detail by remember { mutableStateOf<LessonDetailResponseDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var quiz by remember { mutableStateOf<QuizStartResponseDto?>(null) }
    var quizIndex by remember { mutableStateOf(0) }
    var answers by remember { mutableStateOf<Map<Int, String>>(emptyMap()) }
    var submitting by remember { mutableStateOf(false) }
    var saveError by remember { mutableStateOf<String?>(null) }
    var result by remember { mutableStateOf<QuizSubmitResponseDto?>(null) }
    var completing by remember { mutableStateOf(false) }
    var completed by remember { mutableStateOf<LessonCompleteResponseDto?>(null) }
    var starting by remember { mutableStateOf(false) }
    val session = LocalSession.current

    LaunchedEffect(lessonId) {
        if (lessonId == null) {
            loading = false
            error = "No lesson selected."
            return@LaunchedEffect
        }
        loading = true
        error = null
        try {
            detail = api.pathLesson(lessonId)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            error = e.message ?: "Could not load lesson"
        } finally {
            loading = false
        }
    }

    if (loading) {
        Page(title = "Lesson") { repeat(4) { JSkeleton(Modifier.fillMaxWidth().height(72.dp), radius = 24.dp) } }
        return
    }
    if (error != null || detail == null) {
        Page(title = "Lesson") {
            JCenterState(JI.Alert, c.errorContainer, c.error, "Lesson unavailable", error ?: "This lesson could not be loaded.")
            JButton("Back", { nav.back() }, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
        }
        return
    }

    val lesson = detail!!
    val content = remember(lesson) { lesson.vocabularyContent() }
    val (lessonName, _) = lessonTitle(lesson.title)

    fun startQuiz() {
        if (starting) return
        starting = true
        saveError = null
        scope.launch {
            try {
                quiz = api.pathStartQuiz(lesson.id)
                quizIndex = 0
                answers = emptyMap()
                result = null
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                saveError = extractErrorMessage(e, "Could not start the quiz. Try again.")
            } finally {
                starting = false
            }
        }
    }

    fun backToPath() {
        session.learnSection = 1
        if (completed?.level_up == true) session.learnLevel = null
        nav.tab(JTab.Learn)
    }

    val done = completed
    if (done != null) {
        val next = done.next_lesson_id
        Page(back = false, cta = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                if (next != null) JButton("Continue", { nav.replace(Dest.Lesson, next) })
                JButton("Back to path", { backToPath() }, style = if (next == null) JButtonStyle.Filled else JButtonStyle.Neutral)
            }
        }) {
            JCenterState(JI.Trophy, c.successContainer, c.success, "Lesson complete", lessonName)
            if (done.level_up) {
                JBanner(JBannerKind.Success, "New level: ${done.level.orEmpty().replaceFirstChar { it.uppercase() }}", "You finished every ${lesson.level} lesson.")
            } else if (next == null) {
                JBanner(JBannerKind.Success, "All lessons finished", "You have completed every vocabulary lesson.")
            }
            JStatTile(JI.Bolt, "+${done.xp_awarded}", "XP earned", c.accentContainer, c.onAccentContainer, Modifier.fillMaxWidth())
            result?.let { r ->
                JStatTile(JI.Target, "${r.correct}/${r.total}", "Quiz score", c.primaryContainer, c.onPrimaryContainer, Modifier.fillMaxWidth())
            }
        }
        return
    }

    if (result != null) {
        val r = result!!
        val mayComplete = r.passed || lesson.status == "completed"
        Page(title = lessonName, cta = {
            if (!mayComplete) Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                SaveButton("Try the quiz again", "Preparing your quiz", starting, saveError) { startQuiz() }
                if (!starting) JButton("Review the lesson", { result = null; quiz = null; saveError = null }, style = JButtonStyle.Neutral)
            } else SaveButton("Complete lesson", "Saving your progress", completing, saveError) {
                scope.launch {
                    completing = true
                    saveError = null
                    try {
                        completed = api.pathComplete(lesson.id)
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        saveError = extractErrorMessage(e, "Check your connection and try again.")
                    } finally {
                        completing = false
                    }
                }
            }
        }) {
            BigTitle(if (r.passed) "Quiz passed" else "Not passed yet", if (r.passed) "${r.correct}/${r.total} correct" else "${r.correct}/${r.total} correct. You need 4 to open the next lesson.")
            JTag(if (r.passed) "Passed" else "Keep practicing", background = if (r.passed) c.successContainer else c.accentContainer, color = c.onSurface)
            r.results.forEach { VocabularyResultRow(it) }
        }
        return
    }

    val activeQuiz = quiz
    if (activeQuiz != null) {
        val q = activeQuiz.questions[quizIndex]
        val picked = answers[q.index]
        val scroll = remember(quizIndex) { ScrollState(0) }
        Page(backIcon = JI.Close, scrollState = scroll, overlay = { TopProgress((quizIndex + 1).toFloat() / activeQuiz.total, "${quizIndex + 1} / ${activeQuiz.total}") }, cta = {
            if (picked == null) {
                JButton("Choose an answer", {}, enabled = false)
            } else if (quizIndex < activeQuiz.questions.lastIndex) {
                JButton("Next", { quizIndex++ })
            } else {
                SaveButton("Submit quiz", "Checking your answers", submitting, saveError) {
                    scope.launch {
                        submitting = true
                        saveError = null
                        try {
                            result = api.pathSubmitQuiz(activeQuiz.attempt_id, activeQuiz.questions.mapNotNull { qq ->
                                answers[qq.index]?.let { QuizAnswerRequestDto(qq.index, it) }
                            })
                        } catch (e: CancellationException) {
                            throw e
                        } catch (e: Exception) {
                            saveError = extractErrorMessage(e, "Your answers are still here. Check your connection and try again.")
                        } finally {
                            submitting = false
                        }
                    }
                }
            }
        }) {
            VocabularyQuestionContent(q, picked) { answers = answers + (q.index to it) }
        }
        return
    }

    Page(title = lessonName, cta = {
        SaveButton("Start quiz", "Preparing your quiz", starting, saveError) { startQuiz() }
    }) {
        VocabularyLessonContent(lesson, content)
    }
}

@Composable
internal fun LessonIntroStep(lesson: Lesson, onStart: () -> Unit) {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val t = Jawhar.type
    Page(right = JI.Bookmark, cta = { JButton("Start lesson", onStart) }) {
        Box(
            Modifier.fillMaxWidth().height(230.dp).clip(SquircleShape(48.dp)).background(c.accentContainer)
                .starOrnaments(c.accent, StarSpec(80.dp, 40.dp, 260.dp, 0.35f), StarSpec(320.dp, 220.dp, 200.dp, 0.28f)),
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                JArabic(lesson.pattern, t.arabicWordXL, c.onAccentContainer)
                JTag(lesson.form)
            }
        }
        BigTitle(lesson.title, lesson.subtitle)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            JTag("${lesson.minutes} min", background = c.bgSurfaceVariant, color = c.onSurfaceVariant, icon = JI.Clock)
            JTag("${lesson.wordCount} words", background = c.bgSurfaceVariant, color = c.onSurfaceVariant, icon = JI.Cards)
            JTag("${lesson.quiz.size} questions", background = c.bgSurfaceVariant, color = c.onSurfaceVariant, icon = JI.Help)
        }
        SectionTitle("You will learn")
        listOf(lesson.goals).flatten().forEach {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Box(Modifier.size(22.dp).clip(CircleShape).background(c.primaryContainer), contentAlignment = Alignment.Center) { JIcon(JI.Check, size = 12.dp, tint = c.onPrimaryContainer, strokeWidth = 2.4.dp) }
                JText(it, t.bodyM, c.onSurface)
            }
        }
    }
}

@Composable
internal fun LessonContentStep(step: LessonStep, index: Int, total: Int, onNext: () -> Unit) {
    val c = Jawhar.colors
    val t = Jawhar.type
    Page(backIcon = JI.Close, overlay = { TopProgress((index + 1).toFloat() / total, "${index + 1} / $total") }, cta = { JButton("Continue", onNext) }) {
        Column {
            JText(step.kicker, t.labelS, c.primary)
            JText(step.title, t.headlineM, c.onSurface)
        }
        Column(
            Modifier.fillMaxWidth().clip(SquircleShape(34.dp)).background(c.bgSurfaceVariant).padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            JArabic(step.word ?: "", t.arabicWordL, c.onSurface)
            JText(step.translit ?: "", t.translit, c.onSurfaceVariant)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(top = 8.dp)) {
                step.tags.forEach { JTag(it) }
            }
        }
        JText(step.body, t.bodyL, c.onSurface)
        JInfoCard("Tip", "Tap any Arabic word in a lesson to see its root, pattern and meaning.", tone = JTone.Accent)
    }
}

@Composable
internal fun LessonQuizStep(q: LessonQ, index: Int, total: Int, picked: Int?, onPick: (Int) -> Unit, onBack: () -> Unit, onNext: () -> Unit) {
    val c = Jawhar.colors
    val t = Jawhar.type
    Page(
        backIcon = JI.Close,
        onBack = onBack,
        overlay = { TopProgress((index + 1).toFloat() / total, "${index + 1} / $total") },
        cta = {
            if (picked == null) {
                JButton("Check", {}, enabled = false)
            } else {
                val ok = picked == q.answer
                Column(
                    Modifier.fillMaxWidth().clip(SquircleShape(34.dp)).background(if (ok) c.successContainer else c.errorContainer).padding(20.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        JIcon(if (ok) JI.Check else JI.Close, size = 22.dp, tint = if (ok) c.success else c.error, strokeWidth = 2.2.dp)
                        JText(if (ok) "Correct" else "Not quite", t.titleL, if (ok) c.success else c.error)
                    }
                    JText(q.explain, t.bodyM, c.onSurface)
                    JButton("Continue", onNext)
                }
            }
        },
    ) {
        JText(q.prompt, t.headlineM, c.onSurface)
        q.options.forEachIndexed { i, o ->
            val s = when {
                picked == null -> JQuizState.Default
                i == q.answer -> JQuizState.Correct
                i == picked -> JQuizState.Incorrect
                else -> JQuizState.Default
            }
            JQuizOption(o, listOf("A", "B", "C", "D")[i], s, { if (picked == null) onPick(i) }, arabic = true)
        }
    }
}

@Composable
internal fun LessonCompleteStep(lesson: Lesson, accuracy: Float, onBack: () -> Unit, onContinue: () -> Unit, onReview: () -> Unit) {
    val c = Jawhar.colors
    val t = Jawhar.type
    Page(
        back = false,
        cta = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                JButton("Continue", onContinue)
                JButton("Review mistakes", onReview, style = JButtonStyle.Neutral)
            }
        },
    ) {
        Box(Modifier.fillMaxWidth().padding(top = 24.dp), contentAlignment = Alignment.Center) {
            Box(Modifier.size(330.dp).starOrnaments(c.accent, StarSpec(165.dp, 165.dp, 330.dp, 0.3f), StarSpec(165.dp, 165.dp, 230.dp, 0.4f)), contentAlignment = Alignment.Center) {
                Box(Modifier.size(152.dp).softShadow(CircleShape, 12.dp, 0.3f).clip(CircleShape).background(c.accent), contentAlignment = Alignment.Center) {
                    JIcon(JI.Trophy, size = 68.dp, tint = c.onAccent, strokeWidth = 1.6.dp)
                }
            }
        }
        BigTitle("Lesson complete", lesson.title, center = true)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) { JTag("+${lesson.xp} XP", background = c.accentContainer, color = c.onAccentContainer, height = 36.dp) }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            JStatTile(JI.Target, "${(accuracy * 100).toInt()}%", "Accuracy", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
            JStatTile(JI.Help, lesson.quiz.size.toString(), "Questions", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
            JStatTile(JI.Clock, "${lesson.minutes}", "Minutes", c.infoContainer, c.info, Modifier.weight(1f))
        }
    }
}


@Composable
fun DailyChallengeScreenPreview() {
    val c = Jawhar.colors
    val t = Jawhar.type
    val nav = LocalNav.current
    val api = LocalApi.current
    var verse by remember { mutableStateOf<NahwParseResponseDto?>(null) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        loading = true
        try {
            val v = api.nahwVerse(1, 2)
            verse = NahwParseResponseDto(source = "corpus", tokens = v.tokens)
        } catch (e: Exception) {
            error = true
        } finally {
            loading = false
        }
    }

    Page {
        BigTitle("Daily challenge")
        JTag("Resets in 6h 12m", background = c.accentContainer, color = c.onAccentContainer, icon = JI.Clock, height = 36.dp)
        if (loading) {
            JSkeleton(Modifier.fillMaxWidth().height(216.dp), radius = 34.dp)
        } else if (error) {
            Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                StateScreen(JI.Alert, c.errorContainer, c.error, "Could not load today's challenge", "Check your connection and try again.", "Try again", onPrimary = { loading = true; error = false }, back = true)
            }
        } else {
            HeroCard(color = c.accentContainer, starColor = c.accent, stars = listOf(StarSpec(330.dp, 20.dp, 220.dp, 0.3f))) {
                JText("TODAY", t.labelS, c.onAccentContainer)
                JText("Parse the ayah", t.headlineM, c.onSurface)
                JText("Analyse the ${verse?.tokens?.size ?: 0} words of Al-Fatiha 1:2 and tag each grammatical role.", t.bodyM, c.onSurfaceVariant, Modifier.padding(top = 8.dp))
                Row(Modifier.fillMaxWidth().padding(top = 16.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    JProgressBar(0.25f, Modifier.weight(1f), track = c.bgSurface, fill = c.onAccentContainer)
                    JText("1 of 4 words", t.labelM, c.onAccentContainer)
                }
                Row(Modifier.fillMaxWidth().padding(top = 16.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                    JButton("Continue", { nav.go(Dest.NahwResult, verse) }, Modifier.width(120.dp), JButtonStyle.Accent, height = 36.dp)
                    JTag("+50 XP", background = c.bgSurface, color = c.onAccentContainer, height = 36.dp)
                }
            }
        }
        SectionTitle("More challenges")
        listOf(Triple("Review 10 cards", JI.Cards, "+20 XP"), Triple("Ask the tutor a question", JI.Tutor, "+15 XP"), Triple("Analyse one verb", JI.Tree, "+15 XP")).forEachIndexed { i, (title, ic, xp) ->
            JListItem(title, subtitle = if (i == 0) "Done" else "Open", icon = ic, trailing = {
                JText(xp, t.labelL, c.onSurfaceVariant)
                JIcon(JI.Chevron, size = 20.dp, tint = c.onSurfaceSubtle)
            })
        }
    }
}

@Composable
fun DailyChallengeScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val scope = rememberCoroutineScope()
    if (AppState.galleryEnabled) {
        DailyChallengeScreenPreview()
        return
    }
    if (!AppState.isLoggedIn()) {
        LaunchedEffect(Unit) {
            nav.reset(Dest.GetStarted)
        }
        Box(Modifier.fillMaxSize())
        return
    }

    var challenge by remember { mutableStateOf<com.meher.jawhar.data.api.DailyChallengeResponseDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var apiFailed by remember { mutableStateOf(false) }
    var authFailure by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }
    var selected by remember { mutableStateOf<String?>(null) }
    var result by remember { mutableStateOf<com.meher.jawhar.data.api.DailyChallengeCompleteResponseDto?>(null) }
    var submitting by remember { mutableStateOf(false) }
    var grammarLoading by remember { mutableStateOf(false) }

    LaunchedEffect(retryTick) {
        loading = true
        selected = null
        result = null
        try {
            challenge = api.dailyChallenge()
            apiFailed = false
            authFailure = false
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            apiFailed = true
            authFailure = e.isAuthError()
        } finally {
            loading = false
        }
    }

    Page {
        BigTitle("Daily challenge")
        JTag("One challenge per day", background = c.accentContainer, color = c.onAccentContainer, icon = JI.Clock, height = 36.dp)
        when {
            apiFailed -> {
                Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load today's challenge", if (authFailure) "Please log in to play." else "Jawhar couldn't reach the server. Check your connection and try again.")
                    if (authFailure) {
                        JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.size(150.dp, 44.dp), height = 44.dp)
                    }
                    JButton("Try again", { apiFailed = false; retryTick++ }, Modifier.size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
                }
            }
            loading || challenge == null -> {
                repeat(2) { JSkeleton(Modifier.fillMaxWidth().height(140.dp), radius = 30.dp) }
            }
            else -> {
                val data = challenge!!
                HeroCard(color = c.accentContainer, starColor = c.accent, stars = listOf(StarSpec(330.dp, 20.dp, 220.dp, 0.3f))) {
                    JText("TODAY'S WORD", t.labelS, c.onAccentContainer)
                    JArabic(data.word_text, t.headlineL, c.onSurface)
                    JText("${data.surah_number}:${data.ayah_number} · ${data.prompt}", t.bodyM, c.onSurfaceVariant, Modifier.padding(top = 6.dp))
                    JArabic(data.verse_text_uthmani, t.bodyS, c.onSurfaceVariant, Modifier.padding(top = 8.dp))
                    if (data.completed) {
                        JTag("Completed · best ${data.best_score ?: 0}/1", background = c.bgSurface, color = c.onAccentContainer, height = 32.dp)
                    }
                }
                SectionTitle("Choose the root")
                data.options.forEach { option ->
                    val isSelected = option.id == selected
                    val background = when {
                        result != null && option.id == result!!.correct_option_id -> c.successContainer
                        result != null && isSelected && !result!!.correct -> c.errorContainer
                        isSelected -> c.primaryContainer
                        else -> c.bgSurfaceVariant
                    }
                    Row(
                        Modifier.fillMaxWidth().clip(SquircleShape(24.dp)).background(background)
                            .then(if (result == null && !submitting) Modifier.tappable { selected = option.id } else Modifier)
                            .padding(horizontal = 20.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        JArabic(option.text, t.titleM, c.onSurface, Modifier.weight(1f))
                        if (isSelected) {
                            JIcon(JI.Check, tint = c.primary)
                        }
                    }
                }
                if (result != null) {
                    val r = result!!
                    JCard(Modifier.fillMaxWidth().padding(top = 4.dp), radius = 28.dp) {
                        JText(
                            when {
                                r.already_completed -> "You already played today's challenge."
                                r.correct -> "Correct! +${r.xp_awarded} XP"
                                else -> "Not quite. The root was in the highlighted option. +${r.xp_awarded} XP"
                            },
                            t.titleS,
                            if (r.correct) c.success else c.onSurface,
                        )
                    }
                }
                Row(Modifier.fillMaxWidth().padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                    JButton(
                        if (result?.already_completed == true) "Played" else "Submit answer",
                        {
                            val optionId = selected
                            if (optionId != null && !submitting && result?.already_completed != true) {
                                submitting = true
                                scope.launch {
                                    try {
                                        val response = api.completeDailyChallenge(data.challenge_key, optionId)
                                        result = response
                                        challenge = data.copy(completed = true, best_score = response.score)
                                        apiFailed = false
                                    } catch (e: CancellationException) {
                                        throw e
                                    } catch (e: Exception) {
                                        apiFailed = true
                                        authFailure = e.isAuthError()
                                    } finally {
                                        submitting = false
                                    }
                                }
                            }
                        },
                        Modifier.weight(1f),
                        JButtonStyle.Accent,
                        height = 44.dp,
                    )
                    JButton(
                        "Grammar",
                        {
                            grammarLoading = true
                            scope.launch {
                                try {
                                    val v = api.nahwVerse(data.surah_number, data.ayah_number)
                                    nav.go(Dest.NahwResult, NahwParseResponseDto(source = "corpus", tokens = v.tokens))
                                    grammarLoading = false
                                } catch (e: CancellationException) {
                                    throw e
                                } catch (e: Exception) {
                                    apiFailed = true
                                    grammarLoading = false
                                }
                            }
                        },
                        Modifier.weight(1f),
                        JButtonStyle.Tonal,
                        enabled = !grammarLoading,
                        height = 44.dp,
                    )
                }
            }
        }
        SectionTitle("More challenges")
        listOf(Triple("Review 10 cards", JI.Cards, "+20 XP"), Triple("Ask the tutor a question", JI.Tutor, "+15 XP"), Triple("Analyse one verb", JI.Tree, "+15 XP")).forEachIndexed { i, (title, ic, xp) ->
            JListItem(title, subtitle = if (i == 0) "Done" else "Open", icon = ic, trailing = {
                JText(xp, t.labelL, c.onSurfaceVariant)
                JIcon(JI.Chevron, size = 20.dp, tint = c.onSurfaceSubtle)
            })
        }
    }
}

@Composable
fun NotificationInboxSheet(onDismiss: () -> Unit) {
    JBottomSheet(onDismiss = onDismiss) {
        JSectionLabel("Notifications")
        NotificationInboxContent()
    }
}

@Composable
fun NotificationInboxContent() {
    val c = Jawhar.colors
    val t = Jawhar.type
    val api = LocalApi.current
    val loggedIn = AppState.isLoggedIn()
    var items by remember { mutableStateOf(listOf<com.meher.jawhar.data.api.NotificationDto>()) }
    var unread by remember { mutableStateOf(0) }
    var loading by remember { mutableStateOf(true) }
    var failed by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }
    var readId by remember { mutableStateOf<Int?>(null) }
    var deleteId by remember { mutableStateOf<Int?>(null) }

    LaunchedEffect(retryTick, loggedIn) {
        if (!loggedIn) return@LaunchedEffect
        loading = true
        try {
            val result = api.notifications()
            items = result.items
            unread = result.unread_count
            failed = false
        } catch (_: Exception) {
            failed = true
        } finally {
            loading = false
        }
    }

    LaunchedEffect(readId) {
        val id = readId ?: return@LaunchedEffect
        try {
            api.markNotificationRead(id)
            items = items.map { if (it.id == id) it.copy(read_at = "read") else it }
            unread = (unread - 1).coerceAtLeast(0)
            failed = false
        } catch (_: Exception) {
            failed = true
            retryTick++
        } finally {
            readId = null
        }
    }

    LaunchedEffect(deleteId) {
        val id = deleteId ?: return@LaunchedEffect
        try {
            api.deleteNotification(id)
            items = items.filterNot { it.id == id }
            failed = false
        } catch (_: Exception) {
            failed = true
            retryTick++
        } finally {
            deleteId = null
        }
    }

    if (!loggedIn) {
        JCenterState(JI.Bell, c.primaryContainer, c.primary, "Log in to see notifications", "Your in-app notifications are tied to your account.")
    } else when {
        failed -> {
            Column(Modifier.fillMaxWidth().padding(top = 32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load notifications", "Jawhar couldn't reach the server. Check your connection and try again.")
                JButton("Try again", { failed = false; retryTick++ }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        }
        loading -> repeat(3) { JSkeleton(Modifier.fillMaxWidth().height(64.dp).padding(vertical = 4.dp), radius = 20.dp) }
        items.isEmpty() -> JCenterState(JI.Bell, c.primaryContainer, c.primary, "No notifications yet", "Badge unlocks and in-app reminders will appear here.")
        else -> {
            JText("$unread unread", t.labelL, c.onSurfaceVariant)
            items.forEach { item ->
                JListItem(
                    item.title,
                    subtitle = item.body,
                    icon = if (item.read_at == null) JI.Bell else JI.Check,
                    onClick = if (item.read_at == null) ({ readId = item.id }) else null,
                    trailing = {
                        if (item.read_at == null) JText("New", t.labelS, c.primary)
                        JIcon(JI.Trash, Modifier.tappable { deleteId = item.id }, size = 18.dp, tint = c.onSurfaceSubtle)
                    },
                )
            }
        }
    }
}
