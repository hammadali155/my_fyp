package com.meher.jawhar

import com.meher.jawhar.data.api.ApiClient
import com.meher.jawhar.data.api.BackendConfig
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class BackendConfigJvmTest {
    @Test
    fun bundledFileProvidesTheUrlUsedByTheClient() = runBlocking {
        val api = ApiClient()
        api.loadBaseUrl()
        assertTrue(BackendConfig.url.startsWith("http"))
        assertEquals(BackendConfig.url, api.currentBaseUrl)
        api.close()
    }
}
