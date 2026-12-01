package com.meher.jawhar.data

import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.meher.jawhar.data.api.ApiClient
import com.meher.jawhar.data.api.AuthApi
import com.meher.jawhar.data.api.Session
import com.meher.jawhar.data.storage.SettingsStorage
import com.meher.jawhar.data.storage.createSettingsStorage
import com.meher.jawhar.design.AppFont

val LocalApi = compositionLocalOf { ApiClient() }

enum class ThemeMode { System, Light, Dark }

object AppState {
    val api = ApiClient()
    val storage: SettingsStorage = createSettingsStorage()

    var galleryEnabled: Boolean = false
    var themeMode by mutableStateOf(ThemeMode.System)
    var appFont by mutableStateOf(AppFont.System)
    var isUsingLocalBackend by mutableStateOf(false)
    var isGuestMode by mutableStateOf(false)
    var onboardingCompleted by mutableStateOf(false)

    var arabicTextSize by mutableStateOf(0.6f)
    var showTransliteration by mutableStateOf(true)
    var showTranslation by mutableStateOf(true)
    var dailyGoalMinutes by mutableStateOf(10)
    var notificationsEnabled by mutableStateOf(true)

    init {
        loadSettings()
    }

    fun loadSettings() {
        Session.load(storage)

        val savedTheme = storage.getString("settings.theme_mode")
        if (savedTheme != null) {
            themeMode = try { ThemeMode.valueOf(savedTheme) } catch (_: Exception) { ThemeMode.System }
        }

        val savedFont = storage.getString("settings.app_font")
        if (savedFont != null) {
            appFont = try { AppFont.valueOf(savedFont) } catch (_: Exception) { AppFont.System }
        }

        onboardingCompleted = storage.getBoolean("settings.onboarding_completed", false)
        arabicTextSize = storage.getFloat("settings.arabic_text_size", 0.6f)
        showTransliteration = storage.getBoolean("settings.show_transliteration", true)
        showTranslation = storage.getBoolean("settings.show_translation", true)
        dailyGoalMinutes = storage.getInt("settings.daily_goal_minutes", 10)
        notificationsEnabled = storage.getBoolean("settings.notifications_enabled", true)
    }

    fun updateThemeMode(mode: ThemeMode) {
        themeMode = mode
        storage.putString("settings.theme_mode", mode.name)
    }

    fun updateAppFont(font: AppFont) {
        appFont = font
        storage.putString("settings.app_font", font.name)
    }

    fun updateOnboardingCompleted(completed: Boolean) {
        onboardingCompleted = completed
        storage.putBoolean("settings.onboarding_completed", completed)
    }

    fun updateArabicTextSize(size: Float) {
        arabicTextSize = size
        storage.putFloat("settings.arabic_text_size", size)
    }

    fun updateShowTransliteration(show: Boolean) {
        showTransliteration = show
        storage.putBoolean("settings.show_transliteration", show)
    }

    fun updateShowTranslation(show: Boolean) {
        showTranslation = show
        storage.putBoolean("settings.show_translation", show)
    }

    fun updateDailyGoalMinutes(minutes: Int) {
        dailyGoalMinutes = minutes
        storage.putInt("settings.daily_goal_minutes", minutes)
    }

    fun updateNotificationsEnabled(enabled: Boolean) {
        notificationsEnabled = enabled
        storage.putBoolean("settings.notifications_enabled", enabled)
    }

    fun isLoggedIn(): Boolean = Session.accessToken != null
    fun isAuthenticated(): Boolean = Session.accessToken != null || isGuestMode

    fun enterGuestMode() {
        isGuestMode = true
    }

    fun logout() {
        Session.clear(storage)
        isGuestMode = false
    }

    suspend fun signOut() {
        try {
            if (isLoggedIn()) {
                AuthApi.logout(api)
            }
        } catch (_: Exception) {
        } finally {
            logout()
        }
    }

    suspend fun resolveBackendUrl() {
        api.resolveBaseUrl()
        isUsingLocalBackend = api.isUsingLocalBackend
    }
}

