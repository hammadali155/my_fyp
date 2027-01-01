package com.meher.jawhar.nav

import androidx.compose.foundation.ScrollState
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.meher.jawhar.data.api.SrsCardDto
import com.meher.jawhar.data.api.VerseDto
import com.meher.jawhar.data.api.WordDto

enum class ReaderMode { Surah, Juz }

class ReaderState {
    var loadedSurah: Int? = null
        private set

    var mode by mutableStateOf(ReaderMode.Surah)
        private set

    var juzNumber by mutableStateOf<Int?>(null)
        private set

    var loadedKey: String? = null
        private set

    var surahName by mutableStateOf("Al-Fatiha")
    var verses by mutableStateOf<List<VerseDto>>(emptyList())
    var loading by mutableStateOf(false)
    var loadingMore by mutableStateOf(false)
    var failed by mutableStateOf(false)
    var selectedWord by mutableStateOf<WordDto?>(null)
    var selectedAyah by mutableStateOf(1)
    var selectedSurah by mutableStateOf<Int?>(null)
    var popup by mutableStateOf(false)
    val scroll = ScrollState(0)

    var page by mutableStateOf(0)
        private set

    var total by mutableStateOf(0)
        private set

    val hasMore: Boolean get() = verses.size < total

    fun enterSurah(id: Int, name: String): Boolean {
        val key = "surah:$id"
        if (loadedKey == key) return false
        mode = ReaderMode.Surah
        juzNumber = null
        loadedSurah = id
        loadedKey = key
        surahName = name
        reset()
        return true
    }

    fun enterJuz(juz: Int, name: String): Boolean {
        val key = "juz:$juz"
        if (loadedKey == key) return false
        mode = ReaderMode.Juz
        juzNumber = juz
        loadedSurah = null
        loadedKey = key
        surahName = name
        reset()
        return true
    }

    private fun reset() {
        verses = emptyList()
        selectedWord = null
        selectedAyah = 1
        selectedSurah = null
        popup = false
        failed = false
        loading = true
        loadingMore = false
        page = 0
        total = 0
    }

    fun appendPage(items: List<VerseDto>, total: Int, page: Int) {
        verses = if (page <= 1) items else verses + items
        this.page = page
        this.total = total
    }
}

class ReviewState {
    var queue by mutableStateOf<List<SrsCardDto>>(emptyList())
        private set
    var index by mutableStateOf(0)
        private set
    var back by mutableStateOf(false)
    var loading by mutableStateOf(false)
    var undoAvailable by mutableStateOf(false)
    var suspendedCardIds by mutableStateOf<Set<Int>>(emptySet())
    var capRemainingNew by mutableStateOf<Int?>(null)
    var capMessage by mutableStateOf<String?>(null)
    var lastReviewLogId by mutableStateOf<Int?>(null)

    val card: SrsCardDto? get() = queue.getOrNull(index)

    fun enter(cards: List<SrsCardDto>, showBack: Boolean) {
        if (queue.isNotEmpty()) {
            back = showBack
            return
        }
        queue = cards
        back = showBack
    }

    fun reveal() {
        back = true
    }

    fun advance() {
        back = false
        index++
    }

    fun recordReview(reviewLogId: Int?) {
        lastReviewLogId = reviewLogId
        undoAvailable = reviewLogId != null
    }

    fun markUndone() {
        undoAvailable = false
        lastReviewLogId = null
    }

    fun suspendCurrent(cardId: Int) {
        suspendedCardIds = suspendedCardIds + cardId
    }
}

class ScreenSession {
    val reader = ReaderState()
    val review = ReviewState()
    var learnSection by mutableStateOf(0)
}

val LocalSession = compositionLocalOf { ScreenSession() }
