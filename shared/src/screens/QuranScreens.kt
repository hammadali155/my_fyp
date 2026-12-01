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
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.posLabel
import com.meher.jawhar.data.api.addWordToDeck
import com.meher.jawhar.data.api.createBookmark
import com.meher.jawhar.data.api.deleteBookmark
import com.meher.jawhar.data.api.listBookmarks
import com.meher.jawhar.data.api.getDecks
import com.meher.jawhar.data.api.nahwVerse
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import com.meher.jawhar.data.api.SurahDto
import com.meher.jawhar.data.api.SearchItemDto
import com.meher.jawhar.data.api.search
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import com.meher.jawhar.nav.LocalSession
import kotlinx.coroutines.delay

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun AyahWords(words: List<String>, highlight: List<Int> = emptyList(), onWord: (Int) -> Unit = {}, highlightColor: Color = Jawhar.colors.primaryContainer) {
    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(2.dp)) {
            words.forEachIndexed { i, w ->
                Box(
                    Modifier.clip(SquircleShape(14.dp)).background(if (i in highlight) highlightColor else Color.Transparent).tappable { onWord(i) }.padding(horizontal = 6.dp),
                ) { JArabic(w, Jawhar.type.arabicQuranL, Jawhar.colors.onSurface) }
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
        JText(item.translit, Jawhar.type.translit, c.onSurfaceVariant)
        JText(item.english, Jawhar.type.bodyM, c.onSurface)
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
    var tab by remember { mutableStateOf(0) }
    var surahs by remember { mutableStateOf<List<SurahDto>>(emptyList()) }
    var loading by remember { mutableStateOf(true) }
    var loadError by remember { mutableStateOf(false) }
    var juz by remember { mutableStateOf<List<com.meher.jawhar.data.api.JuzSummaryItemDto>>(emptyList()) }
    var juzLoading by remember { mutableStateOf(false) }
    var juzError by remember { mutableStateOf(false) }
    var bookmarks by remember { mutableStateOf<List<com.meher.jawhar.data.api.BookmarkResponseDto>>(emptyList()) }
    var bookmarksLoading by remember { mutableStateOf(false) }
    var bookmarksError by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) {
        try {
            surahs = api.getSurahs()
        } catch (e: Exception) {
            loadError = true
        } finally {
            loading = false
        }
    }

    LaunchedEffect(tab) {
        when (tab) {
            1 -> {
                juzLoading = true
                juzError = false
                try {
                    juz = api.listJuz().items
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

    Page(back = false, tab = JTab.Quran, right = JI.Bookmark) {
        JText("Quran", t.headlineL, c.onSurface)
        JSearchField(q, { q = it }, "Search surah, ayah or word")
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("Surahs", "Juz", "Bookmarks").forEachIndexed { i, l -> JChip(l, tab == i, { tab = i }) }
        }
        Row(
            Modifier.fillMaxWidth().clip(SquircleShape(30.dp)).background(c.primaryContainer).tappable { nav.go(Dest.Reader) }.padding(20.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                JText("CONTINUE READING", t.labelS, c.onPrimaryContainer.copy(alpha = 0.8f))
                JText("Al-Baqarah · Ayah 142", t.titleM, c.onSurface)
                JProgressBar(0.5f, Modifier.width(200.dp), height = 6.dp, track = c.bgSurface)
            }
            Box(Modifier.size(48.dp).clip(CapsuleShape).background(c.primary), contentAlignment = Alignment.Center) { JIcon(JI.Chevron, size = 20.dp, tint = c.onPrimary, strokeWidth = 2.2.dp) }
        }
        when (tab) {
            1 -> when {
                juzLoading -> JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "Loading Juz…", "")
                juzError -> JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load Juz", "Check your connection and try again.")
                juz.isEmpty() -> JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "No Juz", "")
                else -> juz.forEach { j ->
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
                bookmarksLoading -> JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "Loading bookmarks…", "")
                bookmarksError -> JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load bookmarks", "Check your connection and try again.")
                bookmarks.isEmpty() -> JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "No bookmarks yet", "Save an ayah in the reader and it will appear here.")
                else -> bookmarks.forEach { b ->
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
                loading -> repeat(8) {
                    Row(Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).padding(horizontal = 16.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                        JSkeleton(Modifier.size(40.dp), radius = 20.dp)
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            JSkeleton(Modifier.fillMaxWidth(0.5f).height(14.dp))
                            JSkeleton(Modifier.fillMaxWidth(0.75f).height(11.dp))
                        }
                        JSkeleton(Modifier.size(48.dp, 24.dp))
                    }
                }
                loadError -> JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load surahs", "Check your connection and pull to retry.")
                else -> surahs.filter { q.isBlank() || it.name_english.contains(q, ignoreCase = true) || it.name_transliteration.contains(q, ignoreCase = true) }.forEach { s ->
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
    }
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
    val target = nav.currentArg as? ReaderTarget
    val scope = rememberCoroutineScope()
    var analysing by remember { mutableStateOf(false) }
    var analyseError by remember { mutableStateOf<String?>(null) }
    var bookmarks by remember { mutableStateOf<List<com.meher.jawhar.data.api.BookmarkResponseDto>>(emptyList()) }
    var bookmarkBusy by remember { mutableStateOf(false) }

    val juzNumber = target?.juzNumber
    val surahId = target?.surahId ?: 1
    val key = if (juzNumber != null) "juz:$juzNumber" else "surah:$surahId"

    fun loadPage(page: Int, onDone: () -> Unit = {}) {
        scope.launch {
            if (page <= 1) st.loading = true else st.loadingMore = true
            try {
                val result = if (juzNumber != null) {
                    api.getVersesByJuz(juzNumber, page = page, pageSize = 50)
                } else {
                    api.getVerses(surahId, page = page, pageSize = 50)
                }
                st.appendPage(result.items, result.total, page)
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                st.failed = true
            } finally {
                st.loading = false
                st.loadingMore = false
                onDone()
            }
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
        if (entered) st.scroll.scrollTo(0)
        analyseError = null
        target?.focusAyah?.let { st.selectedAyah = it }
        try {
            st.verses = emptyList()
            val result = if (juzNumber != null) {
                api.getVersesByJuz(juzNumber, page = 1, pageSize = 50)
            } else {
                api.getVerses(surahId, page = 1, pageSize = 50)
            }
            st.appendPage(result.items, result.total, 1)
            val focusAyah = target?.focusAyah
            if (focusAyah != null && juzNumber == null) {
                while (st.hasMore) {
                    val next = st.page + 1
                    val more = api.getVerses(surahId, page = next, pageSize = 50)
                    st.appendPage(more.items, more.total, next)
                }
            }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            st.failed = true
        } finally {
            st.loading = false
        }
        refreshBookmarks()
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
        right = JI.More,
        spacing = 28.dp,
        scrollState = st.scroll,
        cta = {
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
        },
        overlay = {
            WordSheet(
                word = st.selectedWord,
                visible = st.popup,
                onDismiss = { st.popup = false },
                onSarf = {
                    st.popup = false
                    nav.go(Dest.Sarf)
                },
            )
        },
    ) {
        analyseError?.let { message ->
            JInfoCard(
                "Grammar unavailable",
                message,
                tone = JTone.Neutral,
                icon = JI.Alert,
            )
        }
        when {
            st.loading -> repeat(4) {
                JCard(Modifier.fillMaxWidth(), padding = 16.dp) {
                    JSkeleton(Modifier.fillMaxWidth(0.3f).height(14.dp))
                    Spacer(Modifier.height(10.dp))
                    JSkeleton(Modifier.fillMaxWidth().height(48.dp))
                    Spacer(Modifier.height(8.dp))
                    JSkeleton(Modifier.fillMaxWidth(0.7f).height(12.dp))
                }
            }
            st.failed -> JCenterState(JI.WifiOff, c.errorContainer, c.error, "Could not load verses", "Check your connection and try again.")
            st.verses.isEmpty() -> JCenterState(JI.Bookmark, c.bgSurfaceVariant, c.onSurfaceVariant, "No verses", "Nothing to show here.")
            else -> {
                st.verses.forEach { v ->
                    val wordTexts = if (v.words.isNotEmpty()) v.words.map { it.text_uthmani } else v.text_uthmani.split(" ")
                    AyahBlock(
                        AyahItem(
                            number = v.ayah_number,
                            words = wordTexts,
                            translit = "Ayah ${v.ayah_number}",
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
                if (st.hasMore) {
                    JButton(
                        if (st.loadingMore) "Loading…" else "Load more",
                        { if (!st.loadingMore) loadPage(st.page + 1) },
                        Modifier.fillMaxWidth(),
                        style = JButtonStyle.Accent,
                    )
                }
            }
        }
    }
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

    JBottomSheet(onDismiss, visible = visible) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                JText(word?.translation_en ?: "Tap a word to inspect it", t.titleL, c.onSurface)
                if (word?.transliteration != null) JText(word.transliteration, t.translit, c.onSurfaceVariant)
            }
            if (word != null) JArabic(word.text_uthmani, t.arabicWordL, c.onSurface)
        }
        JCard(Modifier.fillMaxWidth(), padding = 8.dp) {
            listOf(
                "Root" to (word?.root ?: "\u2014"),
                "Pattern" to (word?.pattern ?: "\u2014"),
                "Part of speech" to (posLabel(word?.pos_tag) ?: "\u2014"),
                "Lemma" to (word?.lemma ?: "\u2014"),
            ).forEach { (a, b) ->
                Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    JText(a, t.labelM, c.onSurfaceSubtle, Modifier.weight(1f))
                    JText(b, t.titleS, c.onSurface)
                }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOfNotNull(word?.gender, word?.number, word?.tense).forEach {
                JTag(it, background = c.primaryContainer, color = c.onPrimaryContainer)
            }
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
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val top = LocalTopInset.current
    var q by remember { mutableStateOf(if (empty) "xyzq" else "") }
    var tab by remember { mutableStateOf(0) }
    var results by remember { mutableStateOf<List<com.meher.jawhar.data.api.SearchItemDto>>(emptyList()) }
    var searching by remember { mutableStateOf(false) }

    LaunchedEffect(q) {
        if (q.length < 2) { results = emptyList(); return@LaunchedEffect }
        delay(400)
        searching = true
        try { results = api.search(q).items } catch (e: Exception) { results = emptyList() } finally { searching = false }
    }

    Page(
        overlay = {
            Box(Modifier.align(Alignment.TopStart).fillMaxWidth().padding(top = top + 6.dp, start = 72.dp, end = 24.dp)) {
                JSearchField(q, { q = it }, "Search surah, ayah or word")
            }
        },
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("Ayat", "Words", "Roots").forEachIndexed { i, l -> JChip(l, tab == i, { tab = i }) }
        }
        when {
            searching -> repeat(3) {
                JCard(Modifier.fillMaxWidth(), padding = 20.dp) {
                    JSkeleton(Modifier.fillMaxWidth(0.4f).height(12.dp))
                    Spacer(Modifier.height(10.dp))
                    JSkeleton(Modifier.fillMaxWidth().height(32.dp))
                    Spacer(Modifier.height(8.dp))
                    JSkeleton(Modifier.fillMaxWidth(0.8f).height(12.dp))
                }
            }
            q.length >= 2 && results.isEmpty() -> {
                Spacer(Modifier.height(40.dp))
                JCenterState(JI.Search, c.bgSurfaceVariant, c.onSurfaceVariant, "No results for \"$q\"", "Check the spelling, or try the root letters instead.")
            }
            else -> results.forEach { r ->
                JCard(Modifier.fillMaxWidth(), padding = 20.dp) {
                    JText("${r.surah_name_english} ${r.surah_number}:${r.ayah_number}", t.labelM, c.onSurfaceSubtle)
                    Spacer(Modifier.height(8.dp))
                    JArabic(r.text_uthmani, t.arabicQuranM, c.onSurface, Modifier.fillMaxWidth())
                    if (r.translation_en != null) { Spacer(Modifier.height(8.dp)); JText(r.translation_en, t.bodyS, c.onSurfaceVariant) }
                }
            }
        }
    }
}
