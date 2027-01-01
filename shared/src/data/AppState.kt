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
import com.meher.jawhar.design.JawharGlassConfig

val LocalApi = compositionLocalOf { ApiClient() }

enum class ThemeMode { System, Light, Dark }

data class LastRead(val surah: Int, val ayah: Int)

object AppState {
    val api = ApiClient()
    var storage: SettingsStorage = createSettingsStorage()
        private set

    var galleryEnabled: Boolean = false
    var themeMode by mutableStateOf(ThemeMode.System)
    var appFont by mutableStateOf(AppFont.System)
    var isUsingLocalBackend by mutableStateOf(false)
    var isGuestMode by mutableStateOf(false)
    var onboardingCompleted by mutableStateOf(false)
    var lastRead by mutableStateOf<LastRead?>(null)
        private set

    var arabicTextSize by mutableStateOf(0.6f)
    var showTransliteration by mutableStateOf(true)
    var showTranslation by mutableStateOf(true)
    var dailyGoalMinutes by mutableStateOf(10)
    var notificationsEnabled by mutableStateOf(true)
    var liquidGlassEnabled by mutableStateOf(true)
    var glassBlur by mutableStateOf(6f)
    var glassRefractionHeight by mutableStateOf(16f)
    var glassRefractionAmount by mutableStateOf(24f)
    var glassTintOpacity by mutableStateOf(0.35f)
    var glassDepthEffect by mutableStateOf(true)
    var glassChromaticAberration by mutableStateOf(true)

    init {
        loadSettings()
    }

    /** Read and save settings somewhere else; tests use this to leave the real ones alone. */
    fun useStorage(other: SettingsStorage) {
        storage = other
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

        val lastSurah = storage.getInt("reader.last_surah", 0)
        lastRead = if (lastSurah > 0) LastRead(lastSurah, storage.getInt("reader.last_ayah", 1)) else null
        onboardingCompleted = storage.getBoolean("settings.onboarding_completed", false)
        arabicTextSize = storage.getFloat("settings.arabic_text_size", 0.6f)
        showTransliteration = storage.getBoolean("settings.show_transliteration", true)
        showTranslation = storage.getBoolean("settings.show_translation", true)
        dailyGoalMinutes = storage.getInt("settings.daily_goal_minutes", 10)
        notificationsEnabled = storage.getBoolean("settings.notifications_enabled", true)
        liquidGlassEnabled = storage.getBoolean("settings.liquid_glass_enabled", true)
        glassBlur = storage.getFloat("settings.glass_blur", 6f).coerceIn(0f, 24f)
        glassRefractionHeight = storage.getFloat("settings.glass_refraction_height", 16f).coerceIn(0f, 32f)
        glassRefractionAmount = storage.getFloat("settings.glass_refraction_amount", 24f).coerceIn(0f, 48f)
        glassTintOpacity = storage.getFloat("settings.glass_tint_opacity", 0.35f).coerceIn(0.05f, 0.85f)
        glassDepthEffect = storage.getBoolean("settings.glass_depth_effect", true)
        glassChromaticAberration = storage.getBoolean("settings.glass_chromatic_aberration", true)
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

    fun updateLastRead(place: LastRead) {
        if (place == lastRead) return
        lastRead = place
        storage.putInt("reader.last_surah", place.surah)
        storage.putInt("reader.last_ayah", place.ayah)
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

    fun updateLiquidGlassEnabled(enabled: Boolean) {
        liquidGlassEnabled = enabled
        storage.putBoolean("settings.liquid_glass_enabled", enabled)
    }

    fun updateGlassBlur(blurDp: Float) {
        val v = blurDp.coerceIn(0f, 24f)
        glassBlur = v
        storage.putFloat("settings.glass_blur", v)
    }

    fun updateGlassRefractionHeight(heightDp: Float) {
        val v = heightDp.coerceIn(0f, 32f)
        glassRefractionHeight = v
        storage.putFloat("settings.glass_refraction_height", v)
    }

    fun updateGlassRefractionAmount(amountDp: Float) {
        val v = amountDp.coerceIn(0f, 48f)
        glassRefractionAmount = v
        storage.putFloat("settings.glass_refraction_amount", v)
    }

    fun updateGlassTintOpacity(opacity: Float) {
        val v = opacity.coerceIn(0.05f, 0.85f)
        glassTintOpacity = v
        storage.putFloat("settings.glass_tint_opacity", v)
    }

    fun updateGlassDepthEffect(enabled: Boolean) {
        glassDepthEffect = enabled
        storage.putBoolean("settings.glass_depth_effect", enabled)
    }

    fun updateGlassChromaticAberration(enabled: Boolean) {
        glassChromaticAberration = enabled
        storage.putBoolean("settings.glass_chromatic_aberration", enabled)
    }

    fun resetGlassDefaults() {
        updateGlassBlur(6f)
        updateGlassRefractionHeight(16f)
        updateGlassRefractionAmount(24f)
        updateGlassTintOpacity(0.35f)
        updateGlassDepthEffect(true)
        updateGlassChromaticAberration(true)
    }

    fun glassConfig(): JawharGlassConfig = JawharGlassConfig(
        blurDp = glassBlur,
        refractionHeightDp = glassRefractionHeight,
        refractionAmountDp = glassRefractionAmount,
        tintOpacity = glassTintOpacity,
        depthEffect = glassDepthEffect,
        chromaticAberration = glassChromaticAberration,
    )

    fun isLoggedIn(): Boolean = Session.accessToken != null
    fun isAuthenticated(): Boolean = Session.accessToken != null || isGuestMode

    fun enterGuestMode() {
        isGuestMode = true
    }

    fun logout() {
        Session.clear(storage)
        isGuestMode = false
        lastRead = null
        storage.remove("reader.last_surah")
        storage.remove("reader.last_ayah")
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

