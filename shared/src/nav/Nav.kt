package com.meher.jawhar.nav

import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.staticCompositionLocalOf
import com.meher.jawhar.design.JTab

class Route(val dest: String, val arg: Any? = null)

class JNav(start: String) {
    val stack = mutableStateListOf(Route(start))
    var isForward: Boolean = true
        private set
    var isTabSwitch: Boolean = false
        private set

    val current: String get() = stack.last().dest
    val route: Route get() = stack.last()
    val currentArg: Any? get() = route.arg
    val canGoBack: Boolean get() = stack.size > 1

    fun go(id: String, arg: Any? = null) {
        isForward = true
        isTabSwitch = false
        stack.add(Route(id, arg))
    }

    fun replace(id: String, arg: Any? = null) {
        isForward = true
        isTabSwitch = false
        stack[stack.lastIndex] = Route(id, arg)
    }

    fun back() {
        if (stack.size > 1) {
            isForward = false
            isTabSwitch = false
            stack.removeAt(stack.lastIndex)
        }
    }

    fun reset(id: String) {
        isForward = true
        isTabSwitch = false
        stack.clear()
        stack.add(Route(id))
    }

    fun tab(tab: JTab) {
        val target = when (tab) {
            JTab.Home -> Dest.Home
            JTab.Learn -> Dest.Learn
            JTab.Quran -> Dest.Quran
            JTab.Tutor -> Dest.TutorStart
            JTab.Profile -> Dest.Profile
        }
        if (current == target) return
        isForward = true
        isTabSwitch = true
        stack.clear()
        stack.add(Route(target))
    }
}

val LocalNav = staticCompositionLocalOf { JNav(Dest.Splash) }

object Dest {
    const val Splash = "splash"
    const val Welcome1 = "welcome1"
    const val GetStarted = "getStarted"
    const val SignUp = "signUp"
    const val LogIn = "logIn"
    const val Forgot = "forgot"
    const val ResetSent = "s_reset_sent"
    const val Verify = "verify"
    const val Placement = "placement"
    const val DailyGoal = "dailyGoal"
    const val NotifPermission = "notifPermission"
    const val Home = "home"
    const val Learn = "learn"
    const val Quran = "quran"
    const val TutorStart = "tutorStart"
    const val Profile = "profile"
    const val Lesson = "lesson"
    const val Concept = "concept"
    const val ConceptPractice = "conceptPractice"
    const val SurahGoal = "surahGoal"
    const val DailyChallenge = "dailyChallenge"
    const val Reader = "reader"
    const val Sarf = "sarf"
    const val WordFamily = "wordFamily"
    const val Conjugation = "conjugation"
    const val NahwInput = "nahwInput"
    const val NahwResult = "nahwResult"
    const val Search = "search"
    const val TutorChat = "tutorChat"
    const val TutorHistory = "tutorHistory"
    const val FlashFront = "flashFront"
    const val ReviewDone = "reviewDone"
    const val Vocab = "vocab"
    const val DeckDetail = "deckDetail"
    const val Progress = "progress"
    const val Leaderboard = "leaderboard"
    const val Badges = "badges"
    const val EditProfile = "editProfile"
    const val Settings = "settings"
    const val Appearance = "appearance"
    const val NotifSettings = "notifSettings"
    const val Help = "help"
    const val AdminLogin = "adminLogin"
    const val AdminOverview = "adminOverview"
    const val AdminUsers = "adminUsers"
    const val AdminContent = "adminContent"

    val TabDestinations = setOf(Home, Learn, Quran, TutorStart, Profile)
}