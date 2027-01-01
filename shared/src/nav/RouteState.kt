package com.meher.jawhar.nav

import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.meher.jawhar.data.api.JuzSummaryItemDto
import com.meher.jawhar.data.api.MorphologyAnalyzeResponseDto
import com.meher.jawhar.data.api.SrsCardDto
import com.meher.jawhar.data.api.SurahDto
import com.meher.jawhar.data.api.VerseDto
import com.meher.jawhar.data.api.WordDto

enum class ReaderMode { Surah, Juz }

const val READER_PAGE_SIZE = 20
private const val LARGEST_PAGE = 100
private const val KEPT_TEXTS = 12

/** Pages (number to size) that must load before [focusAyah] can be shown. */
fun firstPages(focusAyah: Int?): List<Pair<Int, Int>> {
    val needed = ((focusAyah ?: 1) + READER_PAGE_SIZE - 1) / READER_PAGE_SIZE * READER_PAGE_SIZE
    if (needed <= LARGEST_PAGE) return listOf(1 to needed)
    return (1..(needed + LARGEST_PAGE - 1) / LARGEST_PAGE).map { it to LARGEST_PAGE }
}

private class LoadedText(val verses: List<VerseDto>, val total: Int, val page: Int)

class ReaderState {
    private val opened = LinkedHashMap<String, LoadedText>()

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
    var moreFailed by mutableStateOf(false)
    var focusedRoute: Route? = null
    var selectedWord by mutableStateOf<WordDto?>(null)
    var selectedAyah by mutableStateOf(1)
    var selectedSurah by mutableStateOf<Int?>(null)
    var popup by mutableStateOf(false)
    val list = LazyListState()

    var page by mutableStateOf(0)
        private set

    var total by mutableStateOf(0)
        private set

    val hasMore: Boolean get() = verses.size < total
    val nextPage: Int get() = verses.size / READER_PAGE_SIZE + 1

    fun enterSurah(id: Int, name: String): Boolean {
        val key = "surah:$id"
        if (loadedKey == key) return false
        keepCurrent()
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
        keepCurrent()
        mode = ReaderMode.Juz
        juzNumber = juz
        loadedSurah = null
        loadedKey = key
        surahName = name
        reset()
        return true
    }

    private fun keepCurrent() {
        val key = loadedKey ?: return
        if (verses.isEmpty()) return
        opened.remove(key)
        opened[key] = LoadedText(verses, total, page)
        if (opened.size > KEPT_TEXTS) opened.remove(opened.keys.first())
    }

    private fun reset() {
        val kept = opened[loadedKey]
        verses = kept?.verses ?: emptyList()
        selectedWord = null
        selectedAyah = 1
        selectedSurah = null
        popup = false
        failed = false
        moreFailed = false
        loading = kept == null
        loadingMore = false
        page = kept?.page ?: 0
        total = kept?.total ?: 0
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

class SarfState {
    private var route: Route? = null

    var word by mutableStateOf("")
        private set
    var wordId: Int? = null
        private set
    var result by mutableStateOf<MorphologyAnalyzeResponseDto?>(null)
    var failed by mutableStateOf(false)

    /** Take the word that opened the screen; false when returning to it or when there is none. */
    fun enter(from: Route): Boolean {
        if (from === route) return false
        route = from
        val source = from.arg as? WordDto ?: return false
        edit(source.text_uthmani)
        wordId = source.id
        return true
    }

    fun edit(text: String) {
        word = text
        wordId = null
        result = null
        failed = false
    }
}

class QuranListState {
    var tab by mutableStateOf(0)
    var surahs by mutableStateOf<List<SurahDto>>(emptyList())
    var juz by mutableStateOf<List<JuzSummaryItemDto>>(emptyList())
    val list = LazyListState()
}

class ScreenSession {
    val reader = ReaderState()
    val quranList = QuranListState()
    val sarf = SarfState()
    val review = ReviewState()
    var learnSection by mutableStateOf(0)
}

val LocalSession = compositionLocalOf { ScreenSession() }
