package com.meher.jawhar.data.storage

import android.content.Context
import android.content.SharedPreferences

class AndroidSettingsStorage : SettingsStorage {
    companion object {
        var appContext: Context? = null

        fun init(context: Context) {
            appContext = context.applicationContext
        }

        private fun resolveContext(): Context? {
            if (appContext != null) return appContext
            return try {
                val activityThreadClass = Class.forName("android.app.ActivityThread")
                val currentApplicationMethod = activityThreadClass.getMethod("currentApplication")
                val app = currentApplicationMethod.invoke(null) as? Context
                if (app != null) {
                    appContext = app.applicationContext
                }
                appContext
            } catch (_: Throwable) {
                null
            }
        }
    }

    private val inMemoryFallback = mutableMapOf<String, Any?>()

    private fun getPrefs(): SharedPreferences? {
        val ctx = resolveContext() ?: return null
        return ctx.getSharedPreferences("jawhar_settings", Context.MODE_PRIVATE)
    }

    override fun getString(key: String, defaultValue: String?): String? {
        val prefs = getPrefs() ?: return inMemoryFallback[key] as? String ?: defaultValue
        return prefs.getString(key, defaultValue)
    }

    override fun putString(key: String, value: String?) {
        val prefs = getPrefs()
        if (prefs == null) {
            if (value == null) inMemoryFallback.remove(key) else inMemoryFallback[key] = value
            return
        }
        prefs.edit().apply {
            if (value == null) remove(key) else putString(key, value)
            apply()
        }
    }

    override fun getBoolean(key: String, defaultValue: Boolean): Boolean {
        val prefs = getPrefs() ?: return inMemoryFallback[key] as? Boolean ?: defaultValue
        return prefs.getBoolean(key, defaultValue)
    }

    override fun putBoolean(key: String, value: Boolean) {
        val prefs = getPrefs()
        if (prefs == null) {
            inMemoryFallback[key] = value
            return
        }
        prefs.edit().putBoolean(key, value).apply()
    }

    override fun getInt(key: String, defaultValue: Int): Int {
        val prefs = getPrefs() ?: return (inMemoryFallback[key] as? Number)?.toInt() ?: defaultValue
        return prefs.getInt(key, defaultValue)
    }

    override fun putInt(key: String, value: Int) {
        val prefs = getPrefs()
        if (prefs == null) {
            inMemoryFallback[key] = value
            return
        }
        prefs.edit().putInt(key, value).apply()
    }

    override fun getFloat(key: String, defaultValue: Float): Float {
        val prefs = getPrefs() ?: return (inMemoryFallback[key] as? Number)?.toFloat() ?: defaultValue
        return prefs.getFloat(key, defaultValue)
    }

    override fun putFloat(key: String, value: Float) {
        val prefs = getPrefs()
        if (prefs == null) {
            inMemoryFallback[key] = value
            return
        }
        prefs.edit().putFloat(key, value).apply()
    }

    override fun remove(key: String) {
        val prefs = getPrefs()
        inMemoryFallback.remove(key)
        prefs?.edit()?.remove(key)?.apply()
    }

    override fun clear() {
        val prefs = getPrefs()
        inMemoryFallback.clear()
        prefs?.edit()?.clear()?.apply()
    }
}

actual fun createSettingsStorage(): SettingsStorage = AndroidSettingsStorage()
