package com.meher.jawhar.nav

import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.meher.jawhar.data.api.JuzSummaryItemDto
import com.meher.jawhar.data.api.MorphologyAnalyzeResponseDto
import com.meher.jawhar.data.api.QuranSearchResponseDto
import com.meher.jawhar.data.api.SearchItemDto
import com.meher.jawhar.data.api.SrsCardDto
import com.meher.jawhar.data.api.SurahDto
import com.meher.jawhar.data.api.VerseDto
import com.meher.jawhar.data.api.WordDto
import kotlin.time.TimeSource
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob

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

data class SavedReview(val logId: Int, val intervalDays: Int)

class ReviewRecord(val index: Int, val cardId: Int, val rating: Int)

class ReviewState {
    private var route: Route? = null
    private var startedAt = TimeSource.Monotonic.markNow()
    private var records by mutableStateOf<List<ReviewRecord>>(emptyList())
    private var saved by mutableStateOf<Map<ReviewRecord, SavedReview>>(emptyMap())
    private var failures by mutableStateOf<Set<ReviewRecord>>(emptySet())

    var queue by mutableStateOf<List<SrsCardDto>>(emptyList())
        private set
    var index by mutableStateOf(0)
        private set
    var minutes by mutableStateOf(0)
        private set
    var back by mutableStateOf(false)
    var loading by mutableStateOf(false)
    var failed by mutableStateOf(false)
    var capMessage by mutableStateOf<String?>(null)

    val card: SrsCardDto? get() = queue.getOrNull(index)
    val finished: Boolean get() = queue.isNotEmpty() && index >= queue.size
    val reviewed: Int get() = records.size
    val goodOrEasy: Int get() = records.count { it.rating >= 3 }
    val toRetry: Int get() = records.count { it.rating == 1 }
    val rememberedPercent: Int get() = if (records.isEmpty()) 0 else (reviewed - toRetry) * 100 / reviewed
    val saving: Boolean get() = records.any { it !in saved && it !in failures }
    val unsaved: List<ReviewRecord> get() = records.filter { it in failures }
    val nextReviewDays: Int? get() = records.mapNotNull { saved[it]?.intervalDays }.minOrNull()
    val lastRecord: ReviewRecord? get() = records.lastOrNull()
    val canUndo: Boolean get() = lastRecord in saved

    /** Start a new session; false when coming back to the one already open. */
    fun enter(from: Route): Boolean {
        if (from === route) return false
        route = from
        queue = emptyList()
        records = emptyList()
        saved = emptyMap()
        failures = emptySet()
        index = 0
        minutes = 0
        back = false
        failed = false
        capMessage = null
        loading = true
        return true
    }

    fun load(cards: List<SrsCardDto>) {
        queue = cards
        loading = false
        startedAt = TimeSource.Monotonic.markNow()
    }

    fun reveal() {
        back = true
    }

    fun rate(rating: Int): ReviewRecord {
        val record = ReviewRecord(index, queue[index].id, rating)
        records = records + record
        skip()
        return record
    }

    fun skip() {
        back = false
        index++
        minutes = startedAt.elapsedNow().inWholeMinutes.toInt()
    }

    suspend fun save(record: ReviewRecord, send: suspend (cardId: Int, rating: Int) -> SavedReview) {
        failures = failures - record
        try {
            val result = send(record.cardId, record.rating)
            saved = saved + (record to result)
        } catch (e: CancellationException) {
            failures = failures + record
            throw e
        } catch (_: Exception) {
            failures = failures + record
        }
    }

    fun logIdOf(record: ReviewRecord): Int? = saved[record]?.logId

    fun undone(record: ReviewRecord) {
        records = records - record
        saved = saved - record
        index = record.index
        back = true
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

/** The middle of the slider keeps the designed size. */
fun quranTextScale(size: Float): Float = 0.7f + 0.5f * size.coerceIn(0f, 1f)

fun surahMatches(surah: SurahDto, query: String): Boolean =
    query.isBlank() ||
        surah.number.toString() == query ||
        surah.name_english.contains(query, ignoreCase = true) ||
        surah.name_transliteration.contains(query, ignoreCase = true) ||
        surah.name_arabic.contains(query)

class SearchState {
    private var route: Route? = null

    var query by mutableStateOf("")
    var shownQuery by mutableStateOf("")
        private set
    var results by mutableStateOf<List<SearchItemDto>>(emptyList())
        private set
    var total by mutableStateOf(0)
        private set
    var failed by mutableStateOf(false)
        private set
    var loadingMore by mutableStateOf(false)
        private set
    var nextPage = 1
        private set
    val list = LazyListState()

    /** Start with the words typed on the Quran tab; coming back keeps the results. */
    fun enter(from: Route, preset: String? = null) {
        if (from === route) return
        route = from
        clear()
        query = preset ?: (from.arg as? String).orEmpty()
    }

    fun clear() {
        results = emptyList()
        total = 0
        shownQuery = ""
        failed = false
    }

    suspend fun load(text: String, page: Int, send: suspend (String, Int) -> QuranSearchResponseDto) {
        failed = false
        loadingMore = page > 1
        try {
            val found = send(text, page)
            results = if (page == 1) found.items else results + found.items
            total = found.total
            shownQuery = text
            nextPage = page + 1
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            failed = page == 1
        } finally {
            loadingMore = false
        }
    }
}

class QuranListState {
    var tab by mutableStateOf(0)
    var surahs by mutableStateOf<List<SurahDto>>(emptyList())
    var juz by mutableStateOf<List<JuzSummaryItemDto>>(emptyList())
    val list = LazyListState()
}

/** [scope] outlives every screen, so saving work can finish after its screen closes. */
class ScreenSession(val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)) {
    var learnLevel by mutableStateOf<String?>(null)
    val reader = ReaderState()
    val quranList = QuranListState()
    val search = SearchState()
    val sarf = SarfState()
    val review = ReviewState()
    var learnSection by mutableStateOf(0)

    /** Forget choices that belong to the account that just left. */
    fun forgetAccount() {
        learnLevel = null
        learnSection = 0
    }
}

val LocalSession = compositionLocalOf { ScreenSession() }
