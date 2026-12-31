package com.meher.jawhar.data.api

import com.meher.jawhar.resources.Res

private const val BACKEND_ENV_FILE = "files/backend.env"
private const val BACKEND_URL_KEY = "BACKEND_URL"

object BackendConfig {
    var url: String = ""
        private set

    suspend fun load() {
        if (url.isEmpty()) url = parseBackendUrl(Res.readBytes(BACKEND_ENV_FILE).decodeToString())
    }
}

fun parseBackendUrl(env: String): String {
    val value = env.lineSequence()
        .map { it.trim() }
        .firstOrNull { it.startsWith("$BACKEND_URL_KEY=") }
        ?.substringAfter('=')
        ?.trim()
        ?.trim('"')
        ?.trimEnd('/')
        .orEmpty()
    require(value.startsWith("https://") || value.startsWith("http://")) {
        "Set $BACKEND_URL_KEY to an http(s) address in shared/composeResources/$BACKEND_ENV_FILE"
    }
    return value
}
