package com.meher.jawhar.data

import com.meher.jawhar.data.api.Session
import com.meher.jawhar.data.storage.SettingsStorage
import com.meher.jawhar.design.AppFont
import kotlin.test.BeforeTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class InMemorySettingsStorage : SettingsStorage {
    private val map = mutableMapOf<String, Any?>()

    override fun getString(key: String, defaultValue: String?): String? =
        map[key] as? String ?: defaultValue

    override fun putString(key: String, value: String?) {
        if (value == null) map.remove(key) else map[key] = value
    }

    override fun getBoolean(key: String, defaultValue: Boolean): Boolean =
        map[key] as? Boolean ?: defaultValue

    override fun putBoolean(key: String, value: Boolean) {
        map[key] = value
    }

    override fun getInt(key: String, defaultValue: Int): Int =
        (map[key] as? Number)?.toInt() ?: defaultValue

    override fun putInt(key: String, value: Int) {
        map[key] = value
    }

    override fun getFloat(key: String, defaultValue: Float): Float =
        (map[key] as? Number)?.toFloat() ?: defaultValue

    override fun putFloat(key: String, value: Float) {
        map[key] = value
    }

    override fun remove(key: String) {
        map.remove(key)
    }

    override fun clear() {
        map.clear()
    }
}

class AppStateStorageTest {
    private lateinit var storage: InMemorySettingsStorage

    @BeforeTest
    fun setUp() {
        storage = InMemorySettingsStorage()
        AppState.useStorage(storage)
    }

    @Test
    fun defaultFontIsSystem() {
        assertEquals(AppFont.System, AppState.appFont)
    }

    @Test
    fun sessionSaveAndLoad() {
        Session.save(storage, "access_123", "refresh_456", "Meher Ali", "meher@example.com")
        assertEquals("access_123", Session.accessToken)
        assertEquals("refresh_456", Session.refreshToken)
        assertEquals("Meher Ali", Session.userName)
        assertEquals("meher@example.com", Session.userEmail)

        // Clear in-memory
        Session.accessToken = null
        Session.refreshToken = null
        Session.userName = null
        Session.userEmail = null

        // Load back from storage
        Session.load(storage)
        assertEquals("access_123", Session.accessToken)
        assertEquals("refresh_456", Session.refreshToken)
        assertEquals("Meher Ali", Session.userName)
        assertEquals("meher@example.com", Session.userEmail)
        assertTrue(AppState.isLoggedIn())
        assertTrue(AppState.isAuthenticated())
    }

    @Test
    fun sessionClearRemovesAuthData() {
        Session.save(storage, "acc", "ref", "User", "u@e.com")
        assertTrue(Session.accessToken != null)

        Session.clear(storage)
        assertNull(Session.accessToken)
        assertNull(Session.refreshToken)
        assertNull(Session.userName)
        assertNull(Session.userEmail)
        assertNull(storage.getString("auth.access_token"))

        Session.load(storage)
        assertNull(Session.accessToken)
        assertFalse(AppState.isLoggedIn())
    }

    @Test
    fun appFontPersistence() {
        AppState.updateAppFont(AppFont.Amiri)
        assertEquals(AppFont.Amiri, AppState.appFont)
        assertEquals("Amiri", AppState.storage.getString("settings.app_font"))

        AppState.updateAppFont(AppFont.System)
        assertEquals(AppFont.System, AppState.appFont)
        assertEquals("System", AppState.storage.getString("settings.app_font"))
    }

    @Test
    fun themeModePersistence() {
        AppState.updateThemeMode(ThemeMode.Dark)
        assertEquals(ThemeMode.Dark, AppState.themeMode)
        assertEquals("Dark", AppState.storage.getString("settings.theme_mode"))

        AppState.updateThemeMode(ThemeMode.System)
        assertEquals(ThemeMode.System, AppState.themeMode)
    }

    @Test
    fun lastReadPlacePersistsUntilLogout() {
        AppState.updateLastRead(LastRead(2, 142))
        assertEquals(LastRead(2, 142), AppState.lastRead)
        assertEquals(2, AppState.storage.getInt("reader.last_surah"))

        AppState.loadSettings()
        assertEquals(LastRead(2, 142), AppState.lastRead)

        AppState.logout()
        assertNull(AppState.lastRead)
        AppState.loadSettings()
        assertNull(AppState.lastRead)
    }

    @Test
    fun learningAndReadingPreferencesPersist() {
        AppState.updateDailyGoalMinutes(25)
        assertEquals(25, AppState.dailyGoalMinutes)
        assertEquals(25, AppState.storage.getInt("settings.daily_goal_minutes"))

        AppState.updateArabicTextSize(0.85f)
        assertEquals(0.85f, AppState.arabicTextSize)

        AppState.updateShowTransliteration(false)
        assertFalse(AppState.showTransliteration)

        AppState.updateShowTranslation(false)
        assertFalse(AppState.showTranslation)

        AppState.updateNotificationsEnabled(false)
        assertFalse(AppState.notificationsEnabled)

        AppState.updateOnboardingCompleted(true)
        assertTrue(AppState.onboardingCompleted)

        AppState.updateLiquidGlassEnabled(false)
        assertFalse(AppState.liquidGlassEnabled)
        AppState.updateLiquidGlassEnabled(true)
        assertTrue(AppState.liquidGlassEnabled)

        AppState.updateGlassBlur(10f)
        assertEquals(10f, AppState.glassBlur)
        AppState.updateGlassRefractionHeight(20f)
        assertEquals(20f, AppState.glassRefractionHeight)
        AppState.updateGlassRefractionAmount(32f)
        assertEquals(32f, AppState.glassRefractionAmount)
        AppState.updateGlassTintOpacity(0.25f)
        assertEquals(0.25f, AppState.glassTintOpacity)
        AppState.updateGlassDepthEffect(false)
        assertFalse(AppState.glassDepthEffect)
        AppState.updateGlassChromaticAberration(false)
        assertFalse(AppState.glassChromaticAberration)

        AppState.resetGlassDefaults()
        assertEquals(6f, AppState.glassBlur)
        assertEquals(16f, AppState.glassRefractionHeight)
        assertEquals(24f, AppState.glassRefractionAmount)
        assertEquals(0.35f, AppState.glassTintOpacity)
        assertTrue(AppState.glassDepthEffect)
        assertTrue(AppState.glassChromaticAberration)
    }
}
