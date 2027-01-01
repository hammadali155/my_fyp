package com.meher.jawhar

import com.meher.jawhar.data.api.parseBackendUrl
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class BackendConfigTest {
    @Test
    fun readsUrlAndIgnoresCommentsQuotesAndTrailingSlash() {
        val env = "# BACKEND_URL=https://old.example.com\r\nOTHER=1\r\nBACKEND_URL=\"https://api.example.com/\"\r\n"
        assertEquals("https://api.example.com", parseBackendUrl(env))
    }

    @Test
    fun rejectsMissingOrInvalidUrl() {
        assertFailsWith<IllegalArgumentException> { parseBackendUrl("OTHER=1") }
        assertFailsWith<IllegalArgumentException> { parseBackendUrl("BACKEND_URL=") }
        assertFailsWith<IllegalArgumentException> { parseBackendUrl("BACKEND_URL=example.com") }
    }
}
