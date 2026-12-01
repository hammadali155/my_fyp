package com.meher.jawhar.data.api

import io.ktor.client.HttpClient
import io.ktor.client.engine.okhttp.OkHttp
import io.ktor.client.plugins.HttpTimeout
import io.ktor.client.plugins.contentnegotiation.ContentNegotiation
import io.ktor.client.request.get
import io.ktor.client.statement.bodyAsText
import io.ktor.serialization.kotlinx.json.json

actual fun createHttpClient(): HttpClient = HttpClient(OkHttp) {
    expectSuccess = true
    install(ContentNegotiation) { json(apiJson) }
    install(HttpTimeout) {
        requestTimeoutMillis = 60_000
        connectTimeoutMillis = 10_000
    }
}

actual fun defaultApiBaseUrl(): String = "http://localhost:8000"

actual suspend fun probeLocalBackend(timeoutMs: Int): Boolean {
    val client = HttpClient(OkHttp) {
        install(ContentNegotiation) { json(apiJson) }
        install(HttpTimeout) {
            requestTimeoutMillis = timeoutMs.toLong()
            connectTimeoutMillis = timeoutMs.toLong()
        }
    }
    return try {
        val resp = client.get("${defaultApiBaseUrl()}/health/live")
        resp.status.value == 200 && resp.bodyAsText().contains("\"alive\"")
    } catch (e: Exception) {
        false
    } finally {
        client.close()
    }
}
