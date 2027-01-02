package com.meher.jawhar.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.items
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.meher.jawhar.data.AppState
import com.meher.jawhar.data.LastRead
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.posLabel
import com.meher.jawhar.data.api.addWordToDeck
import com.meher.jawhar.data.api.createBookmark
import com.meher.jawhar.data.api.deleteBookmark
import com.meher.jawhar.data.api.listBookmarks
import com.meher.jawhar.data.api.getDecks
import com.meher.jawhar.data.api.WordGrammarDto
import com.meher.jawhar.data.api.nahwVerse
import com.meher.jawhar.data.api.nahwWord
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import com.meher.jawhar.data.api.SurahDto
import com.meher.jawhar.data.api.search
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import com.meher.jawhar.nav.LocalSession
import com.meher.jawhar.nav.READER_PAGE_SIZE
import com.meher.jawhar.nav.firstPages
import com.meher.jawhar.nav.quranTextScale
import com.meher.jawhar.nav.surahMatches
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest

@Composable
fun quranTextStyle(size: Float = AppState.arabicTextSize): TextStyle {
    val base = Jawhar.type.arabicQuranL
    val scale = quranTextScale(size)
    return base.copy(fontSize = base.fontSize * scale, lineHeight = base.lineHeight * scale)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AyahWords(words: List<String>, highlight: List<Int> = emptyList(), onWord: (Int) -> Unit = {}, highlightColor: Color = Jawhar.colors.primaryContainer) {
    val style = quranTextStyle()
    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
            words.forEachIndexed { i, w ->
                Box(
                    Modifier.background(if (i in highlight) highlightColor else Color.Transparent, SquircleShape(14.dp)).tappable { onWord(i) }.padding(horizontal = 6.dp),
                ) { JArabic(w, style, Jawhar.colors.onSurface) }
            }
        }
    }
}

@Composable
fun AyahBlock(
    item: AyahItem,
    highlight: List<Int> = emptyList(),
    onWord: (Int) -> Unit = {},
    onAnalyse: (() -> Unit)? = null,
    bookmarked: Boolean = false,
    onBookmark: (() -> Unit)? = null,
) {
    val c = Jawhar.colors
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            JStarBadge(item.number.toString(), size = 32.dp)
            AyahWords(item.words, highlight, onWord)
        }
        if (AppState.showTransliteration && item.translit.isNotBlank()) JText(item.translit, Jawhar.type.translit, c.onSurfaceVariant)
        if (AppState.showTranslation && item.english.isNotBlank()) JText(item.english, Jawhar.type.bodyM, c.onSurface)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            if (onAnalyse != null) {
                JText(
                    "View i'rab",
                    Jawhar.type.labelM,
                    c.primary,
                    Modifier.weight(1f).tappable { onAnalyse() },
                )
            }
            if (onBookmark != null) {
                Row(
                    Modifier.tappable { onBookmark() },
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    JIcon(JI.Bookmark, size = 16.dp, tint = if (bookmarked) c.primary else c.onSurfaceVariant)
                    JText(if (bookmarked) "Saved" else "Save", Jawhar.type.labelM, if (bookmarked) c.primary else c.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
fun SurahListScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    var q by remember { mutableStateOf("") }
    val st = LocalSession.current.quranList
    val tab = st.tab
    val surahs = st.surahs
    val juz = st.juz
    var loading by remember { mutableStateOf(st.surahs.isEmpty()) }
    var loadError by remember { mutableStateOf(false) }
    var juzLoading by remember { mutableStateOf(false) }
    var juzError by remember { mutableStateOf(false) }
    var bookmarks by remember { mutableStateOf<List<com.meher.jawhar.data.api.BookmarkResponseDto>>(emptyList()) }
    var bookmarksLoading by remember { mutableStateOf(false) }
    var bookmarksError by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) {
        if (st.surahs.isNotEmpty()) return@LaunchedEffect
        try {
            st.surahs = api.getSurahs()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            loadError = true
        } finally {
            loading = false
        }
    }

    LaunchedEffect(tab) {
        when (tab) {
            1 -> if (st.juz.isEmpty()) {
                juzLoading = true
                juzError = false
                try {
                    st.juz = api.listJuz().items
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    juzError = true
                } finally {
                    juzLoading = false
                }
            }
            2 -> {
                bookmarksLoading = true
                bookmarksError = false
                try {
                    bookmarks = api.listBookmarks().items
                } catch (e: Exception) {
                    bookmarksError = true
                } finally {
                    bookmarksLoading = false
                }
            }
        }
    }

    fun removeBookmark(id: Int) {
        scope.launch {
            try {
                api.deleteBookmark(id)
                bookmarks = bookmarks.filterNot { it.id == id }
            } catch (e: Exception) {
            }
        }
    }

    fun surahName(number: Int): String =
        surahs.firstOrNull { it.number == number }?.name_transliteration ?: "Surah $number"

    val lastRead = AppState.lastRead
    val query = q.trim()
    val shownSurahs = surahs.filter { surahMatches(it, query) }

    Page(back = false, tab = JTab.Quran, right = JI.Bookmark, onRight = { st.tab = 2 }, listState = st.list, list = {
        item { JText("Quran", t.headlineL, c.onSurface) }
        item { JSearchField(q, { q = it }, "Search surahs and ayat") }
        if (query.length >= 2) item {
            JListItem(
                "Search the ayat for \u201c$query\u201d",
                subtitle = "Arabic text and English translation",
                icon = JI.Search,
                onClick = { nav.go(Dest.Search, query) },
            )
        }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("Surahs", "Juz", "Bookmarks").forEachIndexed { i, l -> JChip(l, tab == i, { st.tab = i }) }
            }
        }
        if (lastRead != null) item {
            val total = surahs.firstOrNull { it.number == lastRead.surah }?.verse_count
            Row(
            Modifier.fillMaxWidth().clip(SquircleShape(30.dp)).background(c.primaryContainer).tappable {
                nav.go(Dest.Reader, ReaderTarget(lastRead.surah, surahName(lastRead.surah), focusAyah = lastRead.ayah))
            }.padding(20.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                JText("CONTINUE READING", t.labelS, c.onPrimaryContainer.copy(alpha = 0.8f))
                JText("${surahName(lastRead.surah)} · Ayah ${lastRead.ayah}", t.titleM, c.onSurface)
                if (total != null) JProgressBar(lastRead.ayah.toFloat() / total, Modifier.width(200.dp), height = 6.dp, track = c.bgSurface)
            }
            Box(Modifier.size(48.dp).clip(CapsuleShape).background(c.primary), contentAlignment = Alignment.Center) { JIcon(JI.Chevron, size = 20.dp, tint = c.onPrimary, strokeWidth = 2.2.dp) }
        }
        }
        when (tab) {
            1 -> when {
                juzLoading -> item { JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "Loading Juz…", "") }
                juzError -> item { JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load Juz", "Check your connection and try again.") }
                juz.isEmpty() -> item { JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "No Juz", "") }
                else -> items(juz, key = { "juz${it.juz_number}" }) { j ->
                    Row(
                        Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).tappable {
                            nav.go(Dest.Reader, ReaderTarget(juzNumber = j.juz_number, surahName = "Juz ${j.juz_number}"))
                        }.padding(horizontal = 16.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        JStarBadge(j.juz_number.toString())
                        Column(Modifier.weight(1f)) {
                            JText("Juz ${j.juz_number}", t.titleM, c.onSurface)
                            JText(
                                "${j.start_surah_name} ${j.start_ayah_number} → ${j.end_surah_name} ${j.end_ayah_number} · ${j.verse_count} ayat",
                                t.bodyS,
                                c.onSurfaceVariant,
                            )
                        }
                        JIcon(JI.Chevron, size = 20.dp, tint = c.onSurfaceVariant, strokeWidth = 2.2.dp)
                    }
                }
            }
            2 -> when {
                bookmarksLoading -> item { JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "Loading bookmarks…", "") }
                bookmarksError -> item { JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load bookmarks", "Check your connection and try again.") }
                bookmarks.isEmpty() -> item { JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "No bookmarks yet", "Save an ayah in the reader and it will appear here.") }
                else -> items(bookmarks, key = { "bookmark${it.id}" }) { b ->
                    val surahNumber = b.surah_number ?: 1
                    Row(
                        Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).padding(horizontal = 16.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        Column(
                            Modifier.weight(1f).tappable {
                                nav.go(
                                    Dest.Reader,
                                    ReaderTarget(
                                        surahId = surahNumber,
                                        surahName = surahName(surahNumber),
                                        focusAyah = b.ayah_number ?: 1,
                                    ),
                                )
                            },
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            JText("${surahName(surahNumber)} · Ayah ${b.ayah_number ?: 1}", t.titleM, c.onSurface)
                            b.text_uthmani?.let { JArabic(it, t.arabicBody, c.onSurface) }
                            b.translation_en?.let { JText(it, t.bodyS, c.onSurfaceVariant) }
                            if (!b.note.isNullOrBlank()) JText(b.note, t.bodyS, c.onSurfaceSubtle)
                        }
                        JIcon(JI.Close, size = 18.dp, tint = c.onSurfaceVariant, strokeWidth = 2.dp, modifier = Modifier.tappable { removeBookmark(b.id) })
                    }
                }
            }
            else -> when {
                loading -> items(8) {
                    Row(Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).padding(horizontal = 16.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                        JSkeleton(Modifier.size(40.dp), radius = 20.dp)
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            JSkeleton(Modifier.fillMaxWidth(0.5f).height(14.dp))
                            JSkeleton(Modifier.fillMaxWidth(0.75f).height(11.dp))
                        }
                        JSkeleton(Modifier.size(48.dp, 24.dp))
                    }
                }
                loadError -> item { JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load surahs", "Check your connection and open this tab again.") }
                else -> items(shownSurahs, key = { "surah${it.number}" }) { s ->
                    Row(
                        Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).tappable {
                            nav.go(Dest.Reader, ReaderTarget(s.number, s.name_transliteration))
                        }.padding(horizontal = 16.dp, vertical = 14.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(14.dp),
                    ) {
                        JStarBadge(s.number.toString())
                        Column(Modifier.weight(1f)) {
                            JText(s.name_transliteration, t.titleM, c.onSurface)
                            JText("${s.revelation_place ?: ""} · ${s.verse_count} ayat".trimStart(' ', '·'), t.bodyS, c.onSurfaceVariant)
                        }
                        JArabic(s.name_arabic, t.arabicHeading, c.onSurface)
                    }
                }
            }
        }
    })
}

data class ReaderTarget(
    val surahId: Int = 1,
    val surahName: String = "Al-Fatiha",
    val juzNumber: Int? = null,
    val focusAyah: Int? = null,
)

@Composable
fun AyahReaderScreen(showPopup: Boolean = false) {
    val nav = LocalNav.current
    val api = LocalApi.current
    val st = LocalSession.current.reader
    val c = Jawhar.colors
    val t = Jawhar.type
    val target = remember { nav.currentArg as? ReaderTarget }
    val scope = rememberCoroutineScope()
    var analysing by remember { mutableStateOf(false) }
    var analyseError by remember { mutableStateOf<String?>(null) }
    var bookmarks by remember { mutableStateOf<List<com.meher.jawhar.data.api.BookmarkResponseDto>>(emptyList()) }
    var bookmarkBusy by remember { mutableStateOf(false) }

    val juzNumber = target?.juzNumber
    val surahId = target?.surahId ?: 1
    val key = if (juzNumber != null) "juz:$juzNumber" else "surah:$surahId"

    suspend fun fetch(page: Int, size: Int) =
        if (juzNumber != null) api.getVersesByJuz(juzNumber, page = page, pageSize = size)
        else api.getVerses(surahId, page = page, pageSize = size)

    suspend fun loadFirst(focusAyah: Int?) {
        st.failed = false
        st.loading = true
        try {
            val parts = coroutineScope {
                firstPages(focusAyah).map { (page, size) -> async { fetch(page, size) } }.awaitAll()
            }
            st.appendPage(parts.flatMap { it.items }, parts.first().total, 1)
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            st.failed = true
        } finally {
            st.loading = false
        }
    }

    suspend fun loadMore() {
        if (st.loadingMore || !st.hasMore) return
        st.loadingMore = true
        st.moreFailed = false
        try {
            val page = st.nextPage
            val result = fetch(page, READER_PAGE_SIZE)
            st.appendPage(result.items, result.total, page)
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            st.moreFailed = true
        } finally {
            st.loadingMore = false
        }
    }

    suspend fun refreshBookmarks() {
        try {
            bookmarks = api.listBookmarks().items
        } catch (_: Exception) {
        }
    }

    LaunchedEffect(key, showPopup) {
        if (showPopup) st.popup = true
    }

    LaunchedEffect(key) {
        val entered = if (juzNumber != null) {
            st.enterJuz(juzNumber, "Juz $juzNumber")
        } else {
            st.enterSurah(surahId, target?.surahName ?: "Al-Fatiha")
        }
        analyseError = null
        val focus = target?.focusAyah?.takeIf { juzNumber == null && nav.route !== st.focusedRoute }
        if (focus != null) st.selectedAyah = focus
        if (st.verses.isEmpty() || (focus != null && focus > st.verses.size && st.hasMore)) loadFirst(focus)
        if (focus != null) {
            st.focusedRoute = nav.route
            if (st.verses.isNotEmpty()) st.list.requestScrollToItem((focus - 1).coerceIn(st.verses.indices))
        } else if (entered) {
            st.list.requestScrollToItem(0)
        }
        launch { refreshBookmarks() }
        launch {
            snapshotFlow { st.list.firstVisibleItemIndex }.collectLatest { index ->
                val verse = st.verses.getOrNull(index) ?: return@collectLatest
                delay(600)
                AppState.updateLastRead(LastRead(verse.surah_id, verse.ayah_number))
            }
        }
        snapshotFlow {
            val last = st.list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
            val near = st.hasMore && !st.moreFailed && !st.loadingMore && st.verses.isNotEmpty() && last >= st.verses.size - 8
            near to st.verses.size
        }.collect { (near, _) -> if (near) loadMore() }
    }

    fun analyse(verse: com.meher.jawhar.data.api.VerseDto) {
        if (analysing) return
        st.selectedAyah = verse.ayah_number
        st.selectedSurah = verse.surah_id
        scope.launch {
            analysing = true
            analyseError = null
            try {
                val response = api.nahwVerse(verse.surah_id, verse.ayah_number)
                nav.go(
                    Dest.NahwResult,
                    NahwDisplay(
                        source = "corpus",
                        tokens = response.tokens,
                        surahNumber = response.surah_number,
                        ayahNumber = response.ayah_number,
                        hasAnnotations = response.has_annotations,
                        message = response.message,
                    ),
                )
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                analyseError = "Could not load the grammar for ayah ${verse.ayah_number}. Check your connection and try again."
            } finally {
                analysing = false
            }
        }
    }

    fun toggleBookmark(verse: com.meher.jawhar.data.api.VerseDto) {
        if (bookmarkBusy) return
        scope.launch {
            bookmarkBusy = true
            try {
                val existing = bookmarks.firstOrNull { it.verse_id == verse.id }
                if (existing != null) api.deleteBookmark(existing.id) else api.createBookmark(verse.id)
                refreshBookmarks()
            } catch (_: Exception) {
            } finally {
                bookmarkBusy = false
            }
        }
    }

    fun selectedVerse(): com.meher.jawhar.data.api.VerseDto? =
        st.verses.firstOrNull { it.ayah_number == st.selectedAyah && (st.selectedSurah == null || it.surah_id == st.selectedSurah) }

    Page(
        title = st.surahName,
        right = JI.Sliders,
        onRight = { nav.go(Dest.Appearance) },
        spacing = 28.dp,
        listState = st.list,
        cta = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            analyseError?.let { JBanner(JBannerKind.Error, "Grammar unavailable", it, floating = true) }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
                Row(
                    Modifier
                        .weight(1f)
                        .height(56.dp)
                        .jawharGlass(
                            shape = CapsuleShape,
                            tintColor = c.bgSurface,
                            fallbackAlpha = 0.94f,
                            shadowElevation = 14.dp,
                        )
                        .tappable { val v = selectedVerse(); if (!analysing && v != null) analyse(v) }
                        .padding(horizontal = 22.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    JIcon(JI.Spark, size = 22.dp, tint = c.primary)
                    JText(if (analysing) "Analysing…" else "Analyse verse", t.labelL, c.onSurface, Modifier.weight(1f))
                    JText("Ayah ${st.selectedAyah}", t.labelM, c.onSurfaceSubtle)
                }
                val selectedBookmarked = selectedVerse()?.let { v -> bookmarks.any { it.verse_id == v.id } } ?: false
                JFloatingButton(JI.Bookmark, { val v = selectedVerse(); if (v != null) toggleBookmark(v) }, size = 56.dp, filled = selectedBookmarked)
            }
            }
        },
        overlay = {
            WordSheet(
                word = st.selectedWord,
                visible = st.popup,
                onDismiss = { st.popup = false },
                onSarf = {
                    st.popup = false
                    nav.go(Dest.Sarf, st.selectedWord)
                },
            )
        },
        list = {
            when {
                st.loading && st.verses.isEmpty() -> items(4) {
                    JCard(Modifier.fillMaxWidth(), padding = 16.dp) {
                        JSkeleton(Modifier.fillMaxWidth(0.3f).height(14.dp))
                        Spacer(Modifier.height(10.dp))
                        JSkeleton(Modifier.fillMaxWidth().height(48.dp))
                        Spacer(Modifier.height(8.dp))
                        JSkeleton(Modifier.fillMaxWidth(0.7f).height(12.dp))
                    }
                }
                st.failed -> item {
                    JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load verses", "Check your connection and try again.")
                    JButton("Try again", { scope.launch { loadFirst(target?.focusAyah) } }, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
                }
                st.verses.isEmpty() -> item { JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "No verses", "Nothing to show here.") }
                else -> {
                    items(st.verses, key = { it.id }) { v ->
                        AyahBlock(
                            AyahItem(
                                number = v.ayah_number,
                                words = if (v.words.isNotEmpty()) v.words.map { it.text_uthmani } else v.text_uthmani.split(" "),
                                translit = v.words.mapNotNull { it.transliteration }.joinToString(" "),
                                english = v.translation_en ?: "",
                            ),
                            highlight = emptyList(),
                            onWord = { wIdx ->
                                st.selectedAyah = v.ayah_number
                                st.selectedSurah = v.surah_id
                                st.selectedWord = v.words.getOrNull(wIdx)
                                st.popup = true
                            },
                            onAnalyse = { analyse(v) },
                            bookmarked = bookmarks.any { it.verse_id == v.id },
                            onBookmark = { toggleBookmark(v) },
                        )
                    }
                    if (st.hasMore) item {
                        if (st.moreFailed) JButton("Could not load more. Try again", { st.moreFailed = false }, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
                        else JSkeleton(Modifier.fillMaxWidth().height(96.dp), radius = 26.dp)
                    }
                }
            }
        },
    )
}

@Composable
fun WordSheet(word: com.meher.jawhar.data.api.WordDto?, visible: Boolean, onDismiss: () -> Unit, onSarf: () -> Unit) {
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val scope = rememberCoroutineScope()
    var showDecks by remember { mutableStateOf(false) }
    var decks by remember { mutableStateOf<List<com.meher.jawhar.data.api.DeckDto>>(emptyList()) }
    var deckMsg by remember { mutableStateOf<String?>(null) }
    var grammar by remember(word?.id) { mutableStateOf<WordGrammarDto?>(null) }
    var failed by remember(word?.id) { mutableStateOf(false) }

    LaunchedEffect(word?.id, visible) {
        val id = word?.id ?: return@LaunchedEffect
        if (!visible || grammar != null) return@LaunchedEffect
        failed = false
        try {
            grammar = api.nahwWord(id)
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            failed = true
        }
    }

    JBottomSheet(onDismiss, visible = visible) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                JText(word?.translation_en ?: "Tap a word to inspect it", t.titleL, c.onSurface)
                if (word?.transliteration != null) JText(word.transliteration, t.translit, c.onSurfaceVariant)
            }
            if (word != null) JArabic(word.text_uthmani, t.arabicWordL, c.onSurface)
        }
        val info = grammar
        when {
            info != null -> {
                if (info.parts.isNotEmpty()) WordParts(info.parts)
                WordFacts(info.facts)
                if (info.has_grammar) JText(GRAMMAR_SOURCE_NOTE, t.bodyS, c.onSurfaceSubtle)
            }
            failed -> JBanner(JBannerKind.Offline, "Grammar not loaded", "Check your connection and tap the word again.")
            word != null -> repeat(3) { JSkeleton(Modifier.fillMaxWidth().height(56.dp), radius = 20.dp) }
        }
        if (showDecks) {
            JText("Add to deck", t.labelM, c.onSurfaceSubtle)
            decks.forEach { deck ->
                Row(
                    Modifier.fillMaxWidth().clip(SquircleShape(18.dp)).background(c.bgSurfaceVariant).tappable {
                        val wordId = word?.id ?: return@tappable
                        scope.launch {
                            deckMsg = try {
                                api.addWordToDeck(deck.id, wordId)
                                "Added to ${deck.name}"
                            } catch (_: Exception) {
                                "Already in ${deck.name}"
                            }
                        }
                    }.padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    JText(deck.name, t.titleS, c.onSurface, Modifier.weight(1f))
                    JText("${deck.card_count} cards", t.bodyS, c.onSurfaceVariant)
                }
            }
            deckMsg?.let { JText(it, t.bodyS, c.onSurfaceVariant) }
        }
        TwoButtons(
            if (showDecks) "Close" else "Add to deck",
            {
                if (showDecks) {
                    showDecks = false
                } else {
                    showDecks = true
                    scope.launch { try { decks = api.getDecks() } catch (_: Exception) { } }
                }
            },
            "Open in Sarf",
            onSarf,
        )
    }
}

@Composable
fun SearchScreen(empty: Boolean = false) {
    val nav = LocalNav.current
    val api = LocalApi.current
    val st = LocalSession.current.search
    val route = remember { nav.route }
    val scope = rememberCoroutineScope()
    val c = Jawhar.colors
    val t = Jawhar.type
    val top = LocalTopInset.current

    remember(route) { st.enter(route, if (empty) "xyzq" else null) }

    LaunchedEffect(st.query) {
        val query = st.query.trim()
        if (query.length < 2) { st.clear(); return@LaunchedEffect }
        if (query == st.shownQuery) return@LaunchedEffect
        delay(350)
        st.load(query, 1) { text, page -> api.search(text, page) }
    }

    Page(
        overlay = {
            Box(Modifier.align(Alignment.TopStart).fillMaxWidth().padding(top = top + 6.dp, start = 72.dp, end = 24.dp)) {
                JSearchField(st.query, { st.query = it }, "Search the ayat")
            }
        },
        listState = st.list,
        list = {
            when {
                st.query.trim().length < 2 -> item {
                    JCenterState(JI.Search, c.primaryContainer, c.onPrimaryContainer, "Search the Quran", "Type Arabic words, with or without vowel marks, or English words from the translation.")
                }
                st.failed -> item {
                    JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not search", "Check your connection and try again.")
                    JButton("Try again", { scope.launch { st.load(st.query.trim(), 1) { text, page -> api.search(text, page) } } }, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
                }
                st.shownQuery != st.query.trim() -> items(3) { JSkeleton(Modifier.fillMaxWidth().height(132.dp), radius = 26.dp) }
                st.results.isEmpty() -> item {
                    JCenterState(JI.Search, c.bgSurfaceVariant, c.onSurfaceVariant, "No ayat found", "Check the spelling, or try fewer words.")
                }
                else -> {
                    item { JText(if (st.total == 1) "1 ayah" else "${st.total} ayat", t.labelL, c.onSurfaceVariant) }
                    items(st.results, key = { "${it.surah_number}:${it.ayah_number}" }) { found ->
                        val name = found.surah_name ?: found.surah_name_english
                        Column(
                            Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant)
                                .tappable { nav.go(Dest.Reader, ReaderTarget(found.surah_number, name, focusAyah = found.ayah_number)) }
                                .padding(18.dp),
                            verticalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            JText("$name ${found.surah_number}:${found.ayah_number}", t.labelM, c.onSurfaceSubtle)
                            JArabic(found.text_uthmani, t.arabicQuranM, c.onSurface, Modifier.fillMaxWidth())
                            found.translation_en?.let { JText(it, t.bodyS, c.onSurfaceVariant) }
                        }
                    }
                    if (st.results.size < st.total) item {
                        JButton(
                            if (st.loadingMore) "Loading..." else "Show more",
                            { scope.launch { st.load(st.shownQuery, st.nextPage) { text, page -> api.search(text, page) } } },
                            Modifier.fillMaxWidth(),
                            JButtonStyle.Tonal,
                            enabled = !st.loadingMore,
                        )
                    }
                }
            }
        },
    )
}
