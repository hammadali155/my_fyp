package com.meher.jawhar.data

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

class SubmitTracker {
    var requestId by mutableStateOf(0)
        private set

    var loading by mutableStateOf(false)

    fun submit() {
        requestId++
        loading = true
    }

    fun finish() {
        loading = false
    }
}
