package com.meher.jawhar.data.storage

import kotlinx.browser.localStorage

class WasmSettingsStorage : SettingsStorage {
    override fun getString(key: String, defaultValue: String?): String? =
        localStorage.getItem(key) ?: defaultValue

    override fun putString(key: String, value: String?) {
        if (value == null) localStorage.removeItem(key) else localStorage.setItem(key, value)
    }

    override fun getBoolean(key: String, defaultValue: Boolean): Boolean =
        localStorage.getItem(key)?.toBooleanStrictOrNull() ?: defaultValue

    override fun putBoolean(key: String, value: Boolean) {
        localStorage.setItem(key, value.toString())
    }

    override fun getInt(key: String, defaultValue: Int): Int =
        localStorage.getItem(key)?.toIntOrNull() ?: defaultValue

    override fun putInt(key: String, value: Int) {
        localStorage.setItem(key, value.toString())
    }

    override fun getFloat(key: String, defaultValue: Float): Float =
        localStorage.getItem(key)?.toFloatOrNull() ?: defaultValue

    override fun putFloat(key: String, value: Float) {
        localStorage.setItem(key, value.toString())
    }

    override fun remove(key: String) {
        localStorage.removeItem(key)
    }

    override fun clear() {
        localStorage.clear()
    }
}

actual fun createSettingsStorage(): SettingsStorage = WasmSettingsStorage()
