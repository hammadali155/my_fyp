package com.meher.jawhar.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.meher.jawhar.data.AppState
import com.meher.jawhar.data.ThemeMode
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.api.BadgeDto
import com.meher.jawhar.data.api.UserDto
import com.meher.jawhar.data.api.UserUpdateRequestDto
import com.meher.jawhar.data.api.me
import com.meher.jawhar.data.api.ProgressSummaryDto
import com.meher.jawhar.data.api.LeaderboardResponseDto
import com.meher.jawhar.data.api.leaderboard
import com.meher.jawhar.data.api.progressSummary
import com.meher.jawhar.data.api.badges
import com.meher.jawhar.data.api.updateProfile
import com.meher.jawhar.data.api.notificationSettings
import com.meher.jawhar.data.api.updateNotificationSettings
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import kotlinx.coroutines.CancellationException
import com.meher.jawhar.nav.LocalSession
import com.meher.jawhar.data.api.extractErrorMessage
import com.meher.jawhar.data.api.AuthApi
import com.kyant.backdrop.backdrops.layerBackdrop
import com.kyant.backdrop.backdrops.rememberLayerBackdrop
import kotlin.math.roundToInt
import kotlinx.coroutines.launch

@Composable
fun ProgressScreenPreview() {
    val c = Jawhar.colors
    val t = Jawhar.type
    Page {
        JText("Progress", t.headlineL, c.onSurface)
        HeroCard(color = c.primaryContainer, starColor = c.primary, stars = listOf(StarSpec(340.dp, 10.dp, 180.dp, 0.22f)), radius = 34.dp, padding = 20.dp) {
            JText("YOUR LEVEL", t.labelS, c.onPrimaryContainer.copy(alpha = 0.8f))
            JText("Beginner II", t.headlineM, c.onSurface)
            Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                JProgressBar(0.66f, Modifier.weight(1f), track = c.bgSurface)
                JText("340 XP to Beginner III", t.bodyS, c.onPrimaryContainer)
            }
        }
        JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 20.dp) {
            Row(Modifier.fillMaxWidth()) {
                JText("This week", t.titleM, c.onSurface, Modifier.weight(1f))
                JText("34 min · 5 days", t.labelL, c.onSurfaceVariant)
            }
            Row(Modifier.fillMaxWidth().padding(top = 16.dp).height(150.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Bottom) {
                Mock.weekMinutes.forEachIndexed { i, m ->
                    Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Box(Modifier.size(28.dp, (if (m == 0) 28 else maxOf(28, m * 6)).dp).clip(CapsuleShape).background(if (i == 5) c.accent else if (m > 0) c.primary else c.bgSurfaceHigh))
                        JText(Mock.weekDays[i], t.labelM, if (i == 5) c.onSurface else c.onSurfaceSubtle)
                    }
                }
            }
        }
        JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 20.dp) {
            JText("Topic mastery", t.titleM, c.onSurface)
            Spacer(Modifier.height(12.dp))
            listOf("Vocabulary" to listOf(0.9f, 0.8f, 0.7f, 0.5f, 0.35f, 0.2f), "Sarf" to listOf(0.8f, 0.6f, 0.4f, 0.3f, 0.15f, 0.1f), "Nahw" to listOf(0.6f, 0.4f, 0.25f, 0.15f, 0.1f, 0.05f)).forEach { (label, vals) ->
                Row(Modifier.fillMaxWidth().padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    JText(label, t.labelL, c.onSurfaceVariant, Modifier.weight(2.4f))
                    vals.forEach { v -> Box(Modifier.weight(1f).height(32.dp).clip(SquircleShape(11.dp)).background(c.primary.copy(alpha = 0.12f + 0.88f * v))) }
                }
            }
        }
    }
}

@Composable
fun LeaderboardScreenPreview() {
    val c = Jawhar.colors
    val t = Jawhar.type
    Page(
        cta = {
            Row(
                Modifier.fillMaxWidth().softShadow(SquircleShape(28.dp), 14.dp, 0.3f).clip(SquircleShape(28.dp)).background(c.primaryContainer).padding(horizontal = 16.dp, vertical = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                JText("9", t.titleM, c.onPrimaryContainer, Modifier.size(32.dp), TextAlign.Center)
                JAvatar("MA", size = 40.dp)
                JText("You", t.titleS, c.onSurface, Modifier.weight(1f))
                JText("2,480 XP", t.labelL, c.onPrimaryContainer)
            }
        },
    ) {
        JText("Leaderboard", t.headlineL, c.onSurface)
        JTag("Resets Monday · 3 days", background = c.accentContainer, color = c.onAccentContainer, icon = JI.Clock, height = 36.dp)
        Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.Bottom) {
            listOf(Triple("Hammad A.", "2,910 XP", 2), Triple("Sara K.", "3,240 XP", 1), Triple("Bilal R.", "2,760 XP", 3)).forEach { (n, xp, rank) ->
                val size = if (rank == 1) 72.dp else 56.dp
                Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp), modifier = Modifier.padding(bottom = if (rank == 1) 24.dp else 0.dp)) {
                    Box {
                        JAvatar(n.take(1) + n.substringAfter(" ").take(1), size = size)
                        Box(Modifier.align(Alignment.BottomEnd).size(22.dp).clip(CircleShape).background(if (rank == 1) c.accent else c.bgSurfaceHigh), contentAlignment = Alignment.Center) {
                            JText(rank.toString(), t.labelM, c.onSurface)
                        }
                    }
                    JText(n, t.titleS, c.onSurface)
                    JText(xp, t.labelM, c.onSurfaceVariant)
                }
            }
        }
        Mock.leaders.forEach { r ->
            Row(Modifier.fillMaxWidth().clip(SquircleShape(24.dp)).background(c.bgSurfaceVariant).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                JText(r.rank.toString(), t.titleM, c.onSurfaceVariant, Modifier.size(32.dp), TextAlign.Center)
                JAvatar(r.initials, size = 40.dp)
                JText(r.name, t.titleS, c.onSurface, Modifier.weight(1f))
                JText(r.xp, t.labelL, c.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun RedirectToGetStarted() {
    val nav = LocalNav.current
    LaunchedEffect(Unit) {
        nav.reset(Dest.GetStarted)
    }
    Box(Modifier.fillMaxSize())
}

@Composable
fun BadgesScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type

    if (!AppState.isLoggedIn()) {
        RedirectToGetStarted()
        return
    }

    var filter by remember { mutableStateOf(0) }
    var badges by remember { mutableStateOf<List<BadgeDto>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var apiFailed by remember { mutableStateOf(false) }
    var apiErrorMsg by remember { mutableStateOf<String?>(null) }
    var isAuthFailure by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }

    LaunchedEffect(retryTick) {
        loading = true
        try {
            badges = api.badges()
            apiFailed = false
            apiErrorMsg = null
            isAuthFailure = false
        } catch (e: Exception) {
            apiFailed = true
            isAuthFailure = e.isAuthError()
            apiErrorMsg = if (isAuthFailure) "Please log in to view your badges." else null
        } finally {
            loading = false
        }
    }

    val unlocked = badges.count { it.unlocked }
    Page {
        if (apiFailed) {
            Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load badges", apiErrorMsg ?: "Jawhar couldn't reach the server. Check your connection and try again.")
                if (isAuthFailure) {
                    JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), height = 44.dp)
                }
                JButton("Try again", { apiFailed = false; retryTick++ }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        } else if (loading) {
            repeat(3) {
                Row(Modifier.fillMaxWidth()) {
                    repeat(3) { JSkeleton(Modifier.weight(1f).height(96.dp).padding(4.dp), radius = 20.dp) }
                }
            }
        } else {
            badges.filter { filter == 0 || (filter == 1 && it.unlocked) || (filter == 2 && !it.unlocked) }.chunked(3).forEach { row ->
                Row(Modifier.fillMaxWidth()) {
                    row.forEach { b -> JBadgeTile(b.name, b.description, b.unlocked, Modifier.weight(1f)) }
                    repeat(3 - row.size) { Spacer(Modifier.weight(1f)) }
                }
            }
        }
    }
}

@Composable
fun ProfileScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type

    if (!AppState.isLoggedIn()) {
        RedirectToGetStarted()
        return
    }

    var user by remember { mutableStateOf<UserDto?>(null) }
    var apiFailed by remember { mutableStateOf(false) }
    var apiErrorMsg by remember { mutableStateOf<String?>(null) }
    var isAuthFailure by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }

    LaunchedEffect(retryTick) {
        try {
            user = api.me()
            apiFailed = false
            apiErrorMsg = null
            isAuthFailure = false
        } catch (e: Exception) {
            apiFailed = true
            isAuthFailure = e.isAuthError()
            apiErrorMsg = if (isAuthFailure) "Please log in to view your profile." else null
        }
    }

    val name = user?.name ?: "Loading…"
    val initials = name.split(" ").take(2).joinToString("") { it.take(1) }.uppercase()
    val streak = user?.streak_days ?: 0
    val xp = user?.xp ?: 0
    val level = user?.level ?: "beginner"
    val top = LocalTopInset.current

    Page(
        back = false,
        tab = JTab.Profile,
        overlay = {
            Row(
                Modifier.align(Alignment.TopEnd).padding(top = top + 8.dp, end = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                JFloatingButton(JI.Edit, { nav.go(Dest.EditProfile) }, size = 40.dp)
                JFloatingButton(JI.Sliders, { nav.go(Dest.Settings) })
            }
        },
    ) {
        if (apiFailed) {
            Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load your profile", apiErrorMsg ?: "Jawhar couldn't reach the server. Check your connection and try again.")
                if (isAuthFailure) {
                    JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), height = 44.dp)
                }
                JButton("Try again", { apiFailed = false; retryTick++ }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        } else {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Box(Modifier.size(190.dp).starOrnaments(c.accent, StarSpec(95.dp, 95.dp, 190.dp, 0.3f)), contentAlignment = Alignment.Center) { JAvatar(initials, size = 88.dp) }
            JText(name, t.headlineM, c.onSurface)
            JText("${level.replaceFirstChar { it.uppercase() }} · Joined ${user?.created_at?.take(7) ?: ""}", t.bodyM, c.onSurfaceVariant)
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            JStatTile(JI.Flame, streak.toString(), "Day streak", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
            JStatTile(JI.Bolt, xp.toString(), "Total XP", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
            JStatTile(JI.Cards, "?", "Words learned", c.infoContainer, c.info, Modifier.weight(1f))
        }
        JListItem("Progress", subtitle = "Weekly activity and topic mastery", icon = JI.Chart, onClick = { nav.go(Dest.Progress) })
        JListItem("Leaderboard", subtitle = "This week's rankings", icon = JI.Trophy, onClick = { nav.go(Dest.Leaderboard) })
        JListItem("Badges", subtitle = "Achievements unlocked", icon = JI.Star, onClick = { nav.go(Dest.Badges) })
        JListItem("Bookmarks", subtitle = "Saved ayat and words", icon = JI.Bookmark, onClick = { nav.go(Dest.Quran) })
        }
    }
}

@Composable
private fun DeleteAccountSheet(onDeleted: () -> Unit, onDismiss: () -> Unit) {
    val api = LocalApi.current
    val scope = rememberCoroutineScope()
    val c = Jawhar.colors
    val t = Jawhar.type
    var password by remember { mutableStateOf("") }
    var deleting by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    JBottomSheet({ if (!deleting) onDismiss() }) {
        JText("Delete your account?", t.titleL, c.onSurface, Modifier.fillMaxWidth())
        JText("This erases your lessons, quizzes, flashcards, bookmarks, chats and XP for good. It cannot be undone.", t.bodyM, c.onSurfaceVariant, Modifier.fillMaxWidth())
        error?.let { JBanner(JBannerKind.Error, "Account not deleted", it) }
        JTextField(password, { password = it; error = null }, "Enter your password to confirm", password = true)
        TwoButtons("Keep my account", { if (!deleting) onDismiss() }, if (deleting) "Deleting..." else "Delete for good", {
            if (!deleting && password.isNotEmpty()) scope.launch {
                deleting = true
                try {
                    AuthApi.deleteAccount(api, password)
                    onDeleted()
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    error = extractErrorMessage(e, "Check your connection and try again.")
                } finally {
                    deleting = false
                }
            }
        })
    }
}

@Composable
fun SettingsScreen(showLogout: Boolean = false, showDelete: Boolean = false) {
    val nav = LocalNav.current
    val session = LocalSession.current
    val scope = rememberCoroutineScope()
    val c = Jawhar.colors
    val t = Jawhar.type
    var logout by remember { mutableStateOf(showLogout) }
    var delete by remember { mutableStateOf(showDelete) }
    Page(overlay = {
        if (logout) JDialog("Log out?", "You can log back in at any time. Your progress is saved to your account.", "Log out", {
            scope.launch {
                AppState.signOut()
                session.forgetAccount()
                logout = false
                nav.reset(Dest.GetStarted)
            }
        }, { logout = false }, icon = JI.Logout)
        if (delete) DeleteAccountSheet(
            onDeleted = {
                AppState.logout()
                session.forgetAccount()
                nav.reset(Dest.GetStarted)
            },
            onDismiss = { delete = false },
        )
    }) {
        JText("Settings", t.headlineL, c.onSurface)
        JSectionLabel("Account")
        JListItem("Password", icon = JI.Lock, onClick = { nav.go(Dest.Forgot) })
        JSectionLabel("Learning")
        JListItem("Placement test", subtitle = "Find the level that fits you", icon = JI.Check, onClick = { nav.go(Dest.Placement) })
        JListItem("Daily goal", icon = JI.Target, trailing = { JText("${AppState.dailyGoalMinutes} min", t.labelL, c.onSurfaceVariant); JIcon(JI.Chevron, size = 20.dp, tint = c.onSurfaceSubtle) }, onClick = { nav.go(Dest.DailyGoal) })
        JListItem(
            "In-app notifications",
            subtitle = "Badge unlocks & reminders in Home bell (no OS push permission needed)",
            icon = JI.Bell,
            onClick = { nav.go(Dest.NotifSettings) },
        )
        JSectionLabel("Appearance")
        JListItem(
            "Appearance & reading",
            subtitle = "${AppState.themeMode.name} · ${AppState.appFont.displayName} · Glass ${if (AppState.liquidGlassEnabled) "On" else "Off"} · Text & display",
            icon = JI.Sliders,
            onClick = { nav.go(Dest.Appearance) },
        )
        JSectionLabel("More")
        JListItem("Help and About", icon = JI.Help, onClick = { nav.go(Dest.Help) })
        JListItem("Log out", icon = JI.Logout, tile = c.errorContainer, tileTint = c.error, onClick = { logout = true })
        JListItem("Delete account", icon = JI.Trash, tile = c.errorContainer, tileTint = c.error, onClick = { delete = true })
    }
}

@Composable
fun EditProfileScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val scope = rememberCoroutineScope()
    val c = Jawhar.colors
    var name by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var goal by remember { mutableStateOf("") }
    var saving by remember { mutableStateOf(false) }
    var errorMsg by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(Unit) {
        if (AppState.isLoggedIn()) {
            try {
                val u = api.me()
                name = u.name
                email = u.email
            } catch (_: Exception) {
                errorMsg = "Could not load your profile."
            }
        }
    }

    val initials = name.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1) }.uppercase().ifEmpty { "?" }

    Page(cta = {
        JButton("Save changes", {
            scope.launch {
                if (!AppState.isLoggedIn()) {
                    nav.back()
                    return@launch
                }
                saving = true
                errorMsg = null
                try {
                    api.updateProfile(
                        UserUpdateRequestDto(
                            name = name.takeIf { it.trim().length >= 2 },
                            learning_goal = goal.takeIf { it.isNotBlank() },
                        )
                    )
                    nav.back()
                } catch (_: Exception) {
                    errorMsg = "Could not save changes. Please try again."
                } finally {
                    saving = false
                }
            }
        }, enabled = !saving)
    }) {
        BigTitle("Edit profile")
        if (errorMsg != null) JBanner(JBannerKind.Error, "Profile error", errorMsg!!)
        Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            JAvatar(initials, size = 96.dp)
            Box(Modifier.align(Alignment.BottomCenter).padding(start = 72.dp).size(32.dp).clip(CircleShape).background(c.primary), contentAlignment = Alignment.Center) { JIcon(JI.Edit, size = 16.dp, tint = c.onPrimary) }
        }
        JTextField(name, { name = it }, "Full name", placeholder = "Your name", trailing = JI.User)
        JTextField(email, {}, "Email", helper = "Email cannot be changed", trailing = JI.Mail, keyboardType = KeyboardType.Email)
        JTextField(goal, { goal = it }, "Learning goal", placeholder = "e.g. understand_quran", trailing = JI.Target)
    }
}

@Composable
private fun GlassSliderRow(
    label: String,
    valueText: String,
    fraction: Float,
    onFractionChange: (Float) -> Unit,
) {
    val c = Jawhar.colors
    val t = Jawhar.type
    Column(Modifier.fillMaxWidth()) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            JText(label, t.labelL, c.onSurface)
            JText(valueText, t.labelM, c.primary)
        }
        JSlider(fraction.coerceIn(0f, 1f), onFractionChange)
    }
}

@Composable
fun AppearanceScreen() {
    val c = Jawhar.colors
    val t = Jawhar.type
    var themeIndex by remember {
        mutableStateOf(
            when (AppState.themeMode) {
                ThemeMode.System -> 0
                ThemeMode.Light -> 1
                ThemeMode.Dark -> 2
            }
        )
    }
    LaunchedEffect(AppState.themeMode) {
        themeIndex = when (AppState.themeMode) {
            ThemeMode.System -> 0
            ThemeMode.Light -> 1
            ThemeMode.Dark -> 2
        }
    }
    var size by remember { mutableStateOf(AppState.arabicTextSize) }
    var translit by remember { mutableStateOf(AppState.showTransliteration) }
    var translation by remember { mutableStateOf(AppState.showTranslation) }
    var liquidGlass by remember { mutableStateOf(AppState.liquidGlassEnabled) }
    Page {
        BigTitle("Appearance")
        JSectionLabel("Theme")
        JSegmented(listOf("System", "Light", "Dark"), themeIndex, { index ->
            themeIndex = index
            AppState.updateThemeMode(when (index) {
                0 -> ThemeMode.System
                1 -> ThemeMode.Light
                else -> ThemeMode.Dark
            })
        })
        JListItem("Liquid Glass", subtitle = "Refractive lens & vibrancy on floating controls", icon = JI.Spark, trailing = {
            JSwitch(liquidGlass, {
                liquidGlass = it
                AppState.updateLiquidGlassEnabled(it)
            })
        })
        if (liquidGlass) {
            var blurDp by remember { mutableStateOf(AppState.glassBlur) }
            var refrHeight by remember { mutableStateOf(AppState.glassRefractionHeight) }
            var refrAmount by remember { mutableStateOf(AppState.glassRefractionAmount) }
            var tintOpacity by remember { mutableStateOf(AppState.glassTintOpacity) }
            var depthEffect by remember { mutableStateOf(AppState.glassDepthEffect) }
            var chromatic by remember { mutableStateOf(AppState.glassChromaticAberration) }
            val previewBackdrop = rememberLayerBackdrop()

            JCard(Modifier.fillMaxWidth(), radius = 28.dp, padding = 16.dp) {
                Box(
                    Modifier
                        .fillMaxWidth()
                        .height(112.dp)
                        .clip(SquircleShape(20.dp)),
                ) {
                    Box(
                        Modifier
                            .fillMaxSize()
                            .layerBackdrop(previewBackdrop)
                            .background(Brush.linearGradient(listOf(c.primary, c.info, c.accent)))
                            .starOrnaments(c.onPrimary, StarSpec(60.dp, 20.dp, 140.dp, 0.25f), StarSpec(260.dp, 70.dp, 120.dp, 0.22f))
                            .padding(16.dp),
                        contentAlignment = Alignment.CenterStart,
                    ) {
                        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            JArabic("بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ", t.arabicTitle, c.onPrimary)
                            JText("Drag sliders below to tune refraction", t.bodyS, c.onPrimary.copy(alpha = 0.85f))
                        }
                    }
                    CompositionLocalProvider(LocalBackdrop provides previewBackdrop) {
                        JGlassPill("Live glass preview", Modifier.align(Alignment.Center))
                    }
                }
                GlassSliderRow("Blur radius", "${blurDp.roundToInt()} dp", blurDp / 24f) { f ->
                    val v = f * 24f
                    blurDp = v
                    AppState.updateGlassBlur(v)
                }
                GlassSliderRow("Refraction height", "${refrHeight.roundToInt()} dp", refrHeight / 32f) { f ->
                    val v = f * 32f
                    refrHeight = v
                    AppState.updateGlassRefractionHeight(v)
                }
                GlassSliderRow("Refraction amount", "${refrAmount.roundToInt()} dp", refrAmount / 48f) { f ->
                    val v = f * 48f
                    refrAmount = v
                    AppState.updateGlassRefractionAmount(v)
                }
                GlassSliderRow("Tint opacity", "${(tintOpacity * 100).roundToInt()}%", (tintOpacity - 0.05f) / 0.80f) { f ->
                    val v = 0.05f + f * 0.80f
                    tintOpacity = v
                    AppState.updateGlassTintOpacity(v)
                }
                JListItem("3D depth edge", icon = JI.Layers, trailing = {
                    JSwitch(depthEffect, {
                        depthEffect = it
                        AppState.updateGlassDepthEffect(it)
                    })
                })
                JListItem("Chromatic dispersion", icon = JI.Spark, trailing = {
                    JSwitch(chromatic, {
                        chromatic = it
                        AppState.updateGlassChromaticAberration(it)
                    })
                })
                JButton(
                    "Reset glass defaults",
                    {
                        AppState.resetGlassDefaults()
                        blurDp = AppState.glassBlur
                        refrHeight = AppState.glassRefractionHeight
                        refrAmount = AppState.glassRefractionAmount
                        tintOpacity = AppState.glassTintOpacity
                        depthEffect = AppState.glassDepthEffect
                        chromatic = AppState.glassChromaticAberration
                    },
                    style = JButtonStyle.Tonal,
                    height = 42.dp,
                )
            }
        }
        JSectionLabel("App Font")
        JText("Default is device system font. You can change to any other font:", t.bodyS, c.onSurfaceVariant)
        AppFont.values().forEach { fontOption ->
            val selected = AppState.appFont == fontOption
            Row(
                Modifier
                    .fillMaxWidth()
                    .clip(SquircleShape(18.dp))
                    .background(if (selected) c.primaryContainer else c.bgSurfaceVariant)
                    .tappable { AppState.updateAppFont(fontOption) }
                    .padding(horizontal = 16.dp, vertical = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Column(Modifier.weight(1f)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        JText(fontOption.displayName, t.titleS, if (selected) c.onPrimaryContainer else c.onSurface)
                        if (fontOption == AppFont.System) {
                            JTag("Default", background = c.bgSurface, color = c.onSurfaceVariant)
                        }
                    }
                    JText(fontOption.description, t.bodyS, c.onSurfaceVariant)
                }
                if (selected) {
                    Box(Modifier.size(24.dp).clip(CircleShape).background(c.primary), contentAlignment = Alignment.Center) {
                        JIcon(JI.Check, size = 14.dp, tint = c.onPrimary, strokeWidth = 2.dp)
                    }
                }
            }
        }
        JSectionLabel("Arabic text size")
        JSlider(size, {
            size = it
            AppState.updateArabicTextSize(it)
        })
        JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 20.dp) {
            JArabic("ٱلْحَمْدُ لِلَّهِ رَبِّ ٱلْعَٰلَمِينَ", quranTextStyle(size), c.onSurface, Modifier.fillMaxWidth())
            if (translit) JText("Al-ḥamdu lillāhi rabbil-’ālamīn", t.translit, c.onSurfaceVariant)
            if (translation) JText("Praise belongs to God, Lord of all the worlds.", t.bodyM, c.onSurface, Modifier.padding(top = 4.dp))
        }
        JListItem("Show transliteration", icon = JI.Doc, trailing = {
            JSwitch(translit, {
                translit = it
                AppState.updateShowTransliteration(it)
            })
        })
        JListItem("Show translation", icon = JI.Globe, trailing = {
            JSwitch(translation, {
                translation = it
                AppState.updateShowTranslation(it)
            })
        })
        JListItem("App language", icon = JI.Globe, trailing = { JText("English", t.labelL, c.onSurfaceVariant) })
    }
}

@Composable
fun NotificationSettingsScreen() {
    if (!AppState.isLoggedIn() && !AppState.galleryEnabled) {
        RedirectToGetStarted()
        return
    }
    NotificationSettingsScreenWired()
}

@Composable
fun HelpAboutScreen() {
    val c = Jawhar.colors
    val t = Jawhar.type
    Page {
        BigTitle("Help and About")
        JSectionLabel("Common questions")
        JListItem("How is a word root found?", icon = JI.Tree)
        JListItem("What do the colours mean?", icon = JI.Layers)
        JListItem("How do reviews work?", icon = JI.Cards)
        JListItem("Contact support", icon = JI.Mail)
        Row(Modifier.fillMaxWidth().clip(SquircleShape(30.dp)).background(c.bgSurfaceVariant).padding(16.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            JLogoMark(size = 56.dp)
            Column {
                JText("Jawhar", t.titleM, c.onSurface)
                JText("Version 1.0.0", t.bodyS, c.onSurfaceVariant)
            }
        }
        JInfoCard("Built on open resources", "CAMeL Tools for morphology, Farasa for syntax, and the Quranic Arabic Corpus for word data.", tone = JTone.Info, icon = JI.Info)
        JListItem("Terms and Privacy", icon = JI.Shield)
    }
}

@Composable
fun ProgressScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    if (AppState.galleryEnabled) {
        ProgressScreenPreview()
        return
    }
    if (!AppState.isLoggedIn()) {
        RedirectToGetStarted()
        return
    }

    var summary by remember { mutableStateOf<ProgressSummaryDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var apiFailed by remember { mutableStateOf(false) }
    var authFailure by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }

    LaunchedEffect(retryTick) {
        loading = true
        try {
            summary = api.progressSummary()
            apiFailed = false
            authFailure = false
        } catch (e: Exception) {
            apiFailed = true
            authFailure = e.isAuthError()
        } finally {
            loading = false
        }
    }

    Page {
        JText("Progress", t.headlineL, c.onSurface)
        if (apiFailed) {
            Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load your progress", if (authFailure) "Please log in to see your progress." else "Jawhar couldn't reach the server. Check your connection and try again.")
                if (authFailure) {
                    JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.size(150.dp, 44.dp), height = 44.dp)
                }
                JButton("Try again", { apiFailed = false; retryTick++ }, Modifier.size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        } else if (loading || summary == null) {
            repeat(3) { JSkeleton(Modifier.fillMaxWidth().height(112.dp), radius = 26.dp) }
        } else {
            val data = summary!!
            HeroCard(color = c.primaryContainer, starColor = c.primary, stars = listOf(StarSpec(340.dp, 10.dp, 180.dp, 0.22f)), radius = 34.dp, padding = 20.dp) {
                JText("YOUR LEVEL", t.labelS, c.onPrimaryContainer.copy(alpha = 0.8f))
                JText(data.level.replaceFirstChar { it.uppercase() }, t.headlineM, c.onSurface)
                JText("${data.xp_total} XP earned all time", t.bodyM, c.onPrimaryContainer)
            }
            JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 20.dp) {
                JText("This week", t.titleM, c.onSurface)
                JText("${data.xp_weekly} XP · ${data.active_days} active days", t.labelL, c.onSurfaceVariant)
                val peak = (data.weekly_xp.maxOfOrNull { it.xp } ?: 0).coerceAtLeast(1)
                Row(Modifier.fillMaxWidth().padding(top = 16.dp).height(150.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.Bottom) {
                    data.weekly_xp.forEach { day ->
                        Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Box(Modifier.size(28.dp, (if (day.xp == 0) 4 else (16 + day.xp * 44 / peak)).coerceAtMost(120).dp).clip(CapsuleShape).background(if (day.xp > 0) c.primary else c.bgSurfaceHigh))
                            JText(day.label, t.labelM, if (day.xp > 0) c.onSurface else c.onSurfaceSubtle)
                        }
                    }
                }
            }
            JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 20.dp) {
                JText("Achievements", t.titleM, c.onSurface)
                Spacer(Modifier.height(12.dp))
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
                    JStatTile(JI.Flame, "${data.streak_days}", "Day streak", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
                    JStatTile(JI.Star, "${data.badges_earned}/${data.badges_total}", "Badges", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
fun LeaderboardScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    if (AppState.galleryEnabled) {
        LeaderboardScreenPreview()
        return
    }
    if (!AppState.isLoggedIn()) {
        RedirectToGetStarted()
        return
    }

    var periodIndex by remember { mutableStateOf(0) }
    var board by remember { mutableStateOf<LeaderboardResponseDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var apiFailed by remember { mutableStateOf(false) }
    var authFailure by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }

    LaunchedEffect(periodIndex, retryTick) {
        loading = true
        try {
            board = api.leaderboard(if (periodIndex == 0) "weekly" else "all")
            apiFailed = false
            authFailure = false
        } catch (e: Exception) {
            apiFailed = true
            authFailure = e.isAuthError()
        } finally {
            loading = false
        }
    }

    fun initials(name: String): String =
        name.split(" ").take(2).joinToString("") { it.take(1) }.uppercase()

    val current = board?.current_user
    Page(
        cta = {
            if (current != null) {
                Row(
                    Modifier
                        .fillMaxWidth()
                        .jawharGlass(
                            shape = RoundedCornerShape(28.dp),
                            fallbackShape = SquircleShape(28.dp),
                            tintColor = c.primaryContainer,
                            fallbackAlpha = 1f,
                            minGlassAlpha = 0.72f,
                            shadowElevation = 14.dp,
                        )
                        .padding(horizontal = 16.dp, vertical = 16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    JText("${current.rank}", t.titleM, c.onPrimaryContainer, Modifier.size(32.dp), TextAlign.Center)
                    JAvatar(initials(current.name), size = 40.dp)
                    JText("You", t.titleS, c.onSurface, Modifier.weight(1f))
                    JText("${current.xp} XP", t.labelL, c.onPrimaryContainer)
                }
            }
        },
    ) {
        JText("Leaderboard", t.headlineL, c.onSurface)
        JTag(if (periodIndex == 0) "Resets Monday" else "All time", background = c.accentContainer, color = c.onAccentContainer, icon = JI.Clock, height = 36.dp)
        JSegmented(listOf("This week", "All time"), periodIndex, { periodIndex = it })
        if (apiFailed) {
            Column(Modifier.fillMaxWidth().padding(top = 60.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load the leaderboard", if (authFailure) "Please log in to see rankings." else "Jawhar couldn't reach the server. Check your connection and try again.")
                if (authFailure) {
                    JButton("Log in", { nav.go(Dest.LogIn) }, Modifier.size(150.dp, 44.dp), height = 44.dp)
                }
                JButton("Try again", { apiFailed = false; retryTick++ }, Modifier.size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        } else if (loading || board == null) {
            repeat(4) { JSkeleton(Modifier.fillMaxWidth().height(64.dp), radius = 24.dp) }
        } else {
            val entries = board!!.entries
            if (entries.isEmpty()) {
                JCenterState(JI.Trophy, c.bgSurfaceVariant, c.onSurfaceVariant, "No rankings yet", "Earn XP to appear on the leaderboard.")
            } else {
                Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.Bottom) {
                    entries.take(3).forEach { entry ->
                        val size = if (entry.rank == 1) 72.dp else 56.dp
                        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp), modifier = Modifier.padding(bottom = if (entry.rank == 1) 24.dp else 0.dp)) {
                            Box {
                                JAvatar(initials(entry.name), size = size)
                                Box(Modifier.align(Alignment.BottomEnd).size(22.dp).clip(CircleShape).background(if (entry.rank == 1) c.accent else c.bgSurfaceHigh), contentAlignment = Alignment.Center) {
                                    JText("${entry.rank}", t.labelM, c.onSurface)
                                }
                            }
                            JText(entry.name, t.titleS, c.onSurface)
                            JText("${entry.xp} XP", t.labelM, c.onSurfaceVariant)
                        }
                    }
                }
                entries.drop(3).forEach { entry ->
                    Row(Modifier.fillMaxWidth().clip(SquircleShape(24.dp)).background(c.bgSurfaceVariant).padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        JText("${entry.rank}", t.titleM, c.onSurfaceVariant, Modifier.size(32.dp), TextAlign.Center)
                        JAvatar(initials(entry.name), size = 40.dp)
                        JText(entry.name, t.titleS, c.onSurface, Modifier.weight(1f))
                        JText("${entry.xp} XP", t.labelL, c.onSurfaceVariant)
                    }
                }
            }
        }
    }
}

@Composable
fun NotificationSettingsScreenWired() {
    val c = Jawhar.colors
    val t = Jawhar.type
    val api = LocalApi.current
    var settings by remember { mutableStateOf<com.meher.jawhar.data.api.NotificationSettingsDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var failed by remember { mutableStateOf(false) }
    var retryTick by remember { mutableStateOf(0) }
    var pendingUpdate by remember { mutableStateOf<kotlinx.serialization.json.JsonObject?>(null) }

    LaunchedEffect(retryTick) {
        if (AppState.galleryEnabled && !AppState.isLoggedIn()) {
            settings = com.meher.jawhar.data.api.NotificationSettingsDto(
                id = 0,
                in_app_enabled = true,
                email_enabled = false,
                push_enabled = false,
                reminder_time = "20:00",
            )
            loading = false
            return@LaunchedEffect
        }
        loading = true
        try {
            settings = api.notificationSettings()
            failed = false
        } catch (_: Exception) {
            failed = true
        } finally {
            loading = false
        }
    }

    LaunchedEffect(pendingUpdate) {
        val body = pendingUpdate ?: return@LaunchedEffect
        try {
            settings = api.updateNotificationSettings(body)
            failed = false
        } catch (_: Exception) {
            failed = true
        } finally {
            pendingUpdate = null
        }
    }

    val reminderIndex = when (settings?.reminder_time) {
        null -> 0
        "08:00" -> 1
        else -> 2
    }

    Page {
        BigTitle("Notifications", "Reminders and achievements stay inside Jawhar.")
        if (failed) {
            Column(Modifier.fillMaxWidth().padding(top = 80.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
                JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load notification settings", "Jawhar couldn't reach the server. Check your connection and try again.")
                JButton("Try again", { failed = false; retryTick++ }, Modifier.align(Alignment.CenterHorizontally).size(150.dp, 44.dp), JButtonStyle.Tonal, height = 44.dp)
            }
        } else if (loading || settings == null) {
            repeat(3) { JSkeleton(Modifier.fillMaxWidth().height(64.dp).padding(vertical = 4.dp), radius = 20.dp) }
        } else {
            JSectionLabel("In-app notifications")
            JListItem(
                "In-app notifications",
                subtitle = "Badge unlocks and learning reminders",
                icon = JI.Bell,
                trailing = {
                    JSwitch(settings?.in_app_enabled == true, { enabled ->
                        pendingUpdate = com.meher.jawhar.data.api.notificationSettingsPatch(inAppEnabled = enabled)
                    })
                },
            )
            JSectionLabel("Reminder time")
            JSegmented(listOf("Off", "8:00 AM", "8:00 PM"), reminderIndex, onSelect = { index ->
                pendingUpdate = com.meher.jawhar.data.api.notificationSettingsPatch(
                    reminderTime = when (index) {
                        0 -> null
                        1 -> "08:00"
                        else -> "20:00"
                    },
                    includeReminderTime = true,
                )
            })
            JSectionLabel("Not available yet")
            JListItem("Email notifications", subtitle = "Email delivery is not available in this build", icon = JI.Mail, trailing = { JText("Off", t.labelL, c.onSurfaceVariant) })
            JListItem("Push notifications", subtitle = "Device push is not available in this build", icon = JI.Bell, trailing = { JText("Off", t.labelL, c.onSurfaceVariant) })
            JInfoCard("In-app only", "Jawhar does not ask for device notification permission. Messages appear in the bell on Home.", icon = JI.Info)
        }
    }
}
