package com.meher.jawhar.data.storage

import java.util.prefs.Preferences

class JvmSettingsStorage : SettingsStorage {
    private val prefs: Preferences = Preferences.userNodeForPackage(JvmSettingsStorage::class.java)

    override fun getString(key: String, defaultValue: String?): String? =
        prefs.get(key, defaultValue)

    override fun putString(key: String, value: String?) {
        if (value == null) prefs.remove(key) else prefs.put(key, value)
    }

    override fun getBoolean(key: String, defaultValue: Boolean): Boolean =
        prefs.getBoolean(key, defaultValue)

    override fun putBoolean(key: String, value: Boolean) {
        prefs.putBoolean(key, value)
    }

    override fun getInt(key: String, defaultValue: Int): Int =
        prefs.getInt(key, defaultValue)

    override fun putInt(key: String, value: Int) {
        prefs.putInt(key, value)
    }

    override fun getFloat(key: String, defaultValue: Float): Float =
        prefs.getFloat(key, defaultValue)

    override fun putFloat(key: String, value: Float) {
        prefs.putFloat(key, value)
    }

    override fun remove(key: String) {
        prefs.remove(key)
    }

    override fun clear() {
        prefs.clear()
    }
}

actual fun createSettingsStorage(): SettingsStorage = JvmSettingsStorage()
