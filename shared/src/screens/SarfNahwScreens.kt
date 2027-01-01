package com.meher.jawhar.screens

import androidx.compose.foundation.Canvas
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
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.posLabel
import com.meher.jawhar.data.SubmitTracker
import com.meher.jawhar.data.api.MorphologyAnalyzeResponseDto
import com.meher.jawhar.data.api.WordFamilyResponseDto
import com.meher.jawhar.data.api.ConjugateResponseDto
import com.meher.jawhar.data.api.getDecks
import com.meher.jawhar.data.api.srsCreateCard
import com.meher.jawhar.data.api.NahwParseResponseDto
import com.meher.jawhar.data.api.NahwParserInfoDto
import com.meher.jawhar.data.api.NahwTokenDto
import com.meher.jawhar.data.api.NahwVerseResponseDto
import com.meher.jawhar.data.api.VerseDto
import com.meher.jawhar.data.api.nahwParse
import com.meher.jawhar.data.api.nahwParsers
import com.meher.jawhar.nahw.NahwNode
import com.meher.jawhar.nahw.NahwSentence
import com.meher.jawhar.nahw.buildNahwForest
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import com.meher.jawhar.nav.LocalSession
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

data class NahwExample(val ref: String, val text: String)

/** The corpus writes "ـ" for a word that has no root. */
fun realRoot(root: String?): String? = root?.takeIf { it.isNotBlank() && it != "ـ" }

fun nahwExample(ref: String, verse: VerseDto): NahwExample = NahwExample(ref, verse.text_uthmani)

data class NahwDisplay(
    val source: String,
    val tokens: List<NahwTokenDto>,
    val surahNumber: Int? = null,
    val ayahNumber: Int? = null,
    val hasAnnotations: Boolean = true,
    val message: String? = null,
)

fun nahwDisplay(arg: Any?): NahwDisplay? = when (arg) {
    is NahwDisplay -> arg
    is NahwParseResponseDto -> NahwDisplay(arg.source, arg.tokens)
    is NahwVerseResponseDto -> NahwDisplay(
        source = "corpus",
        tokens = arg.tokens,
        surahNumber = arg.surah_number,
        ayahNumber = arg.ayah_number,
        hasAnnotations = arg.has_annotations,
        message = arg.message,
    )
    else -> null
}

private val NAHW_EXAMPLE_REFS = listOf(
    "Al-Fatiha 1:2" to (1 to 2),
    "Al-Ikhlas 112:1" to (112 to 1),
    "Al-Baqarah 2:255" to (2 to 255),
)

const val NAHW_PARSER_CAMELPARSER = "camelparser2.0"
const val NAHW_PARSER_FARASA = "farasa"

private val NAHW_PARSER_OPTIONS = listOf(
    "CamelParser 2.0" to NAHW_PARSER_CAMELPARSER,
    "Farasa" to NAHW_PARSER_FARASA,
)

fun humanizeNahwParser(source: String): String = when (source.trim().lowercase()) {
    NAHW_PARSER_CAMELPARSER -> "CamelParser 2.0"
    NAHW_PARSER_FARASA -> "Farasa"
    else -> source
}

fun nahwResultLabel(source: String): String =
    if (source == "corpus") "Verified corpus annotation"
    else "Machine-parsed by ${humanizeNahwParser(source)} — may contain errors"

@Composable
fun SarfEngineScreen(timeout: Boolean = false) {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val scope = rememberCoroutineScope()
    val st = LocalSession.current.sarf
    val route = remember { nav.route }
    val failed = st.failed || timeout
    val result = st.result
    var decks by remember { mutableStateOf<List<com.meher.jawhar.data.api.DeckDto>>(emptyList()) }
    var showDecks by remember { mutableStateOf(false) }
    var deckMsg by remember { mutableStateOf<String?>(null) }
    val submitTracker = remember { SubmitTracker() }

    LaunchedEffect(route) {
        if (st.enter(route)) submitTracker.submit()
    }

    LaunchedEffect(submitTracker.requestId) {
        if (submitTracker.requestId == 0) return@LaunchedEffect
        st.failed = false
        st.result = null
        try {
            st.result = api.analyzeFull(st.word, st.wordId)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            st.failed = true
        } finally {
            submitTracker.finish()
        }
    }

    val root = realRoot(result?.root)
    val showResult = result != null

    Page(
        title = "Sarf Engine",
        right = JI.More,
        cta = {
            if (failed) JButton("Back", { nav.back() }, style = JButtonStyle.Neutral)
            else if (root != null) {
                val r = result
                TwoButtons(
                    "Word family",
                    { nav.go(Dest.WordFamily, root) },
                    "Conjugation",
                    { nav.go(Dest.Conjugation, ConjugationNavArg(root = root, form = r?.detected_form?.form_number ?: 1, lemma = r?.lemma)) },
                )
            }
        },
    ) {
        JCard(Modifier.fillMaxWidth(), radius = 30.dp, padding = 20.dp) {
            JText("ARABIC WORD", t.labelS, c.onSurfaceSubtle)
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
                BasicTextField(st.word, { st.edit(it) }, Modifier.fillMaxWidth(), textStyle = t.arabicQuranL.copy(color = c.onSurface), cursorBrush = SolidColor(c.primary), singleLine = true)
            }
            if (st.word.isEmpty()) JText("Type an Arabic word, or tap one in the Quran", t.bodyS, c.onSurfaceVariant)
            JButton("Analyse", { submitTracker.submit() }, Modifier.width(112.dp), height = 36.dp, enabled = !submitTracker.loading && st.word.isNotBlank())
        }
        when {
            submitTracker.loading -> {
                JSkeleton(Modifier.fillMaxWidth().height(120.dp), radius = 34.dp)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    repeat(2) { JSkeleton(Modifier.weight(1f).height(72.dp), radius = 22.dp) }
                }
            }
            failed -> {
                Column(Modifier.fillMaxWidth().clip(SquircleShape(34.dp)).background(c.errorContainer).padding(24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(Modifier.size(44.dp).clip(CircleShape).background(c.bgSurface), contentAlignment = Alignment.Center) { JIcon(JI.Clock, size = 22.dp, tint = c.error) }
                    JText("The analyser is taking too long", t.headlineS, c.onSurface)
                    JText("This can happen with long sentences or a slow connection. Your word was not lost.", t.bodyM, c.onSurfaceVariant)
                    JButton("Try again", { submitTracker.submit() }, Modifier.width(120.dp), height = 40.dp)
                }
            }
            showResult -> {
                val r = result!!
                val rootLetters = root.orEmpty().filterNot { it.isWhitespace() }.map { it.toString() }
                HeroCard(color = c.primaryContainer, starColor = c.primary, stars = listOf(StarSpec(330.dp, 20.dp, 220.dp, 0.2f))) {
                    JText("ROOT", t.labelS, c.onPrimaryContainer)
                    if (root == null) JText("This word has no root", t.titleL, c.onSurface, Modifier.padding(vertical = 12.dp))
                    else CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
                        Row(Modifier.fillMaxWidth().padding(vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                            rootLetters.forEach { l ->
                                Box(Modifier.size(56.dp).clip(CircleShape).background(c.bgSurface), contentAlignment = Alignment.Center) { JArabic(l, t.arabicHeading, c.onPrimaryContainer) }
                            }
                        }
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Column(Modifier.weight(1f)) { JText("Pattern", t.labelM, c.onPrimaryContainer.copy(alpha = 0.8f)); JText(r.pattern ?: "—", t.titleM, c.onSurface) }
                        Column(Modifier.weight(1f)) { JText("Lemma", t.labelM, c.onPrimaryContainer.copy(alpha = 0.8f)); JText(r.lemma ?: "—", t.titleM, c.onSurface) }
                    }
                    r.detected_form?.let { form ->
                        JText("Form ${form.form_number}: ${form.name}", t.labelM, c.onPrimaryContainer.copy(alpha = 0.9f))
                    }
                }
                if (r.feature_labels.isNotEmpty()) {
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        r.feature_labels.forEach { label -> JTag(label) }
                    }
                }
                listOf(
                    "Part of speech" to (r.pos_label ?: posLabel(r.pos_tag) ?: "—"),
                    "Pattern" to (r.pattern ?: "—"),
                    "Source" to (r.source ?: "—"),
                    "In corpus" to if (r.is_quranic == true) "Yes" else "No",
                ).chunked(2).forEach { pair ->
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        pair.forEach { (a, b) ->
                            Column(Modifier.weight(1f).clip(SquircleShape(22.dp)).background(c.bgSurfaceVariant).padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                JText(a, t.labelM, c.onSurfaceSubtle)
                                JText(b, t.titleM, c.onSurface)
                            }
                        }
                    }
                }
                JButton(if (showDecks) "Hide decks" else "Add to deck", {
                    showDecks = !showDecks
                    if (showDecks && decks.isEmpty()) scope.launch { try { decks = api.getDecks() } catch (_: Exception) { } }
                }, style = JButtonStyle.Tonal)
                if (showDecks) {
                    decks.forEach { deck ->
                        Row(
                            Modifier.fillMaxWidth().clip(SquircleShape(18.dp)).background(c.bgSurfaceVariant).tappable {
                                scope.launch {
                                    deckMsg = try {
                                        api.srsCreateCard("vocabulary", r.word, r.lemma ?: r.word, r.root, deckId = deck.id)
                                        "Added to ${deck.name}"
                                    } catch (_: Exception) {
                                        "Could not add to ${deck.name}"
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
            }
        }
    }
}

@Composable
fun WordFamilyScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val root = remember { realRoot(nav.currentArg as? String) }
    var filter by remember { mutableStateOf(0) }
    var family by remember { mutableStateOf<WordFamilyResponseDto?>(null) }
    var loading by remember { mutableStateOf(true) }

    LaunchedEffect(root) {
        loading = true
        try { family = root?.let { api.wordFamily(it) } } catch (e: CancellationException) { throw e } catch (_: Exception) { family = null } finally { loading = false }
    }

    val groups = family?.groups ?: emptyList()
    val allColors = listOf(c.primaryContainer, c.accentContainer, c.infoContainer, c.successContainer, c.errorContainer)
    val nodes = groups.take(5).mapIndexed { i, g ->
        Triple(g.lemma ?: posLabel(g.pos_tag) ?: "?", allColors[i % allColors.size], -90.0 + i * 72.0)
    }

    Page(title = "Word family", right = JI.More) {
        Box(Modifier.fillMaxWidth().height(300.dp), contentAlignment = Alignment.Center) {
            Canvas(Modifier.size(300.dp)) {
                val r = 112.dp.toPx()
                val ctr = Offset(size.width / 2f, size.height / 2f)
                drawCircle(c.outline, radius = r, center = ctr, style = Stroke(2.dp.toPx(), cap = StrokeCap.Round, pathEffect = PathEffect.dashPathEffect(floatArrayOf(2f, 16f))))
                nodes.forEach { n ->
                    val a = n.third * PI / 180.0
                    drawLine(c.outline, ctr, Offset(ctr.x + (r * cos(a)).toFloat(), ctr.y + (r * sin(a)).toFloat()), strokeWidth = 1.5.dp.toPx())
                }
            }
            Box(Modifier.size(104.dp).softShadow(CircleShape, 12.dp, 0.3f).clip(CircleShape).background(c.primary), contentAlignment = Alignment.Center) {
                JArabic((family?.root ?: root).orEmpty(), t.arabicHeading, c.onPrimary)
            }
            nodes.forEach { n ->
                val a = n.third * PI / 180.0
                Box(Modifier.offset(x = (112 * cos(a)).dp, y = (112 * sin(a)).dp).size(76.dp).clip(CircleShape).background(n.second), contentAlignment = Alignment.Center) {
                    JArabic(n.first, t.arabicTitle, c.onSurface)
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("All", "Verbs", "Nouns", "Participles").forEachIndexed { i, l -> JChip(l, filter == i, { filter = i }) }
        }
        if (loading) {
            repeat(4) { JSkeleton(Modifier.fillMaxWidth().height(52.dp), radius = 26.dp) }
        } else {
            val filtered = when (filter) {
                1 -> groups.filter { it.pos_tag?.startsWith("V") == true }
                2 -> groups.filter { it.pos_tag == "N" || it.pos_tag == "PN" }
                3 -> groups.filter { it.pos_tag?.contains("PART") == true }
                else -> groups
            }
            filtered.forEach { g ->
                Row(Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).padding(horizontal = 20.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        JText(g.lemma ?: "—", t.titleM, c.onSurface)
                        JText("${posLabel(g.pos_tag) ?: "—"} · ${g.count} occurrences", t.bodyS, c.onSurfaceVariant)
                    }
                    if (g.lemma != null) JArabic(g.lemma, t.arabicHeading, c.onSurface)
                }
            }
        }
    }
}

data class ConjugationNavArg(val root: String, val form: Int = 1, val lemma: String? = null)

@Composable
fun ConjugationScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val arg = remember { nav.currentArg as? ConjugationNavArg }
    val root = arg?.root?.takeIf { it.isNotBlank() } ?: "كتب"
    var tense by remember { mutableStateOf(0) }
    var voice by remember { mutableStateOf(0) }
    var formIdx by remember { mutableStateOf(((arg?.form ?: 1) - 1).coerceIn(0, 9)) }
    val formNumber = formIdx + 1
    var conjugation by remember { mutableStateOf<ConjugateResponseDto?>(null) }
    var loading by remember { mutableStateOf(false) }
    var loadError by remember { mutableStateOf<String?>(null) }

    LaunchedEffect(root, formNumber) {
        loading = true
        loadError = null
        try {
            conjugation = api.conjugate(root, formNumber)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            loadError = e.message ?: "Could not load conjugation"
            conjugation = null
        } finally {
            loading = false
        }
    }

    val tenseKey = when (tense) { 1 -> "present"; 2 -> "imperative"; else -> "past" }
    val voiceKey = if (voice == 1) "passive" else "active"
    val selectedTable = conjugation?.tables?.firstOrNull { it.tense == tenseKey && it.voice == voiceKey }

    Page(title = "Conjugation", right = JI.More) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                JText(conjugation?.form_name ?: "Verb form", t.titleL, c.onSurface)
                JText("Form $formNumber · Root ${root.toList().joinToString(" ")}", t.bodyM, c.onSurfaceVariant)
                if (arg?.lemma != null) JText(arg.lemma, t.bodyS, c.onSurfaceSubtle)
            }
            JArabic(conjugation?.past ?: root, t.arabicWordL, c.onSurface)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("Past", "Present", "Command").forEachIndexed { i, l -> JChip(l, tense == i, { tense = i }) }
        }
        JSegmented(listOf("Active", "Passive"), voice, { voice = it })
        if (loading) {
            repeat(6) { JSkeleton(Modifier.fillMaxWidth().height(52.dp), radius = 18.dp) }
        } else if (loadError != null) {
            JInfoCard(loadError ?: "Could not load conjugation", "Check your connection and try again.", tone = JTone.Neutral, icon = JI.Alert)
        } else if (conjugation?.supported == false) {
            JInfoCard(
                conjugation?.unsupported_reason ?: "This root pattern is not yet supported.",
                "Generated grammar table — not corpus-verified.",
                tone = JTone.Neutral,
                icon = JI.Info,
            )
        } else {
            conjugation?.disclaimer?.let {
                JInfoCard(it, "", tone = JTone.Neutral, icon = JI.Info)
            }
            if (selectedTable == null) {
                JInfoCard("No table for this combination", "Try a different tense or voice.", tone = JTone.Neutral, icon = JI.Info)
            } else {
                selectedTable.rows.forEach { row ->
                    Row(
                        Modifier.fillMaxWidth().clip(SquircleShape(18.dp)).background(c.bgSurfaceVariant).padding(horizontal = 16.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(Modifier.weight(1f)) {
                            JText(row.pronoun_en, t.labelM, c.onSurfaceSubtle)
                            JArabic(row.pronoun, t.arabicTitle, c.onSurfaceVariant)
                        }
                        if (row.form == "—") JText("—", t.bodyM, c.onSurfaceSubtle)
                        else JArabic(row.form, t.arabicTitle, c.onSurface)
                    }
                }
            }
            if (!conjugation?.notes.isNullOrEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    conjugation!!.notes.forEach { note -> JText("• $note", t.bodyS, c.onSurfaceVariant) }
                }
            }
        }
        JText("Verb form", t.labelM, c.onSurfaceSubtle)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X").forEachIndexed { i, l ->
                JChip(l, formIdx == i, { formIdx = i })
            }
        }
    }
}

@Composable
fun NahwInputScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val scope = rememberCoroutineScope()
    var text by remember { mutableStateOf("") }
    var examples by remember { mutableStateOf<List<NahwExample>>(emptyList()) }
    var examplesLoading by remember { mutableStateOf(true) }
    var loading by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf(false) }
    var errorMessage by remember { mutableStateOf("") }
    var selectedParser by remember { mutableStateOf("camelparser2.0") }
    var parsers by remember { mutableStateOf<List<NahwParserInfoDto>>(emptyList()) }

    LaunchedEffect(Unit) {
        try {
            parsers = api.nahwParsers().parsers
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            parsers = emptyList()
        }
    }

    LaunchedEffect(Unit) {
        val loaded = NAHW_EXAMPLE_REFS.mapNotNull { (ref, reference) ->
            try {
                nahwExample(ref, api.getVerseByRef(reference.first, reference.second))
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                null
            }
        }
        examples = loaded
        text = loaded.firstOrNull()?.text ?: ""
        examplesLoading = false
    }

    Page(title = "Nahw Parser", right = JI.More, cta = {
        val parserBlocked = parsers.firstOrNull { it.id == selectedParser }?.available == false
        if (loading) {
            JButton("Parsing…", {}, enabled = false)
        } else {
            JButton("Parse sentence", {
                scope.launch {
                    loading = true
                    error = false
                    try {
                        val result = api.nahwParse(text, parser = selectedParser)
                        nav.go(Dest.NahwResult, result)
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        error = true
                        errorMessage = e.message ?: "Parse failed"
                    } finally {
                        loading = false
                    }
                }
            }, enabled = text.isNotBlank() && !parserBlocked)
        }
    }) {
        if (error) {
            JInfoCard(
                "Parser unavailable for this sentence",
                "$errorMessage\nYou can still use the corpus examples below while the parser is unavailable.",
                tone = JTone.Neutral,
                icon = JI.Alert,
            )
        }
        SectionTitle("Parser")
        JSegmented(
            options = NAHW_PARSER_OPTIONS.map { (label, id) ->
                val info = parsers.firstOrNull { it.id == id }
                if (info != null && !info.available) "$label (unavailable)" else label
            },
            selected = NAHW_PARSER_OPTIONS.indexOfFirst { it.second == selectedParser }.coerceAtLeast(0),
            onSelect = { selectedParser = NAHW_PARSER_OPTIONS[it].second },
        )
        val selectedInfo = parsers.firstOrNull { it.id == selectedParser }
        if (selectedInfo != null && !selectedInfo.available) {
            val fallbackHint =
                if (selectedParser != "camelparser2.0" && parsers.firstOrNull { it.id == "camelparser2.0" }?.available == true) {
                    "CamelParser 2.0 and the verified corpus examples below still work."
                } else {
                    "The verified corpus examples below still work."
                }
            JInfoCard(
                "${humanizeNahwParser(selectedParser)} is not available",
                "${selectedInfo.detail ?: "The parser service is not running."} $fallbackHint",
                tone = JTone.Neutral,
                icon = JI.Alert,
            )
        }
        JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 20.dp) {
            JText("ARABIC SENTENCE", t.labelS, c.onSurfaceSubtle)
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
                BasicTextField(text, { text = it }, Modifier.fillMaxWidth().padding(vertical = 8.dp), textStyle = t.arabicQuranL.copy(color = c.onSurface), cursorBrush = SolidColor(c.primary))
            }
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                JText("${text.length} / 200", t.bodyS, c.onSurfaceSubtle, Modifier.weight(1f))
                Box(Modifier.size(28.dp).clip(CircleShape).background(c.bgSurfaceHigh).tappable { text = "" }, contentAlignment = Alignment.Center) { JIcon(JI.Close, size = 14.dp, tint = c.onSurfaceVariant, strokeWidth = 2.dp) }
            }
        }
        JText("Parsing can take a few seconds; the parser model is warmed when the sidecar starts.", t.bodyS, c.onSurfaceSubtle)
        if (loading) {
            JSkeleton(Modifier.fillMaxWidth().height(120.dp), radius = 34.dp)
        }
        SectionTitle("Try an example")
        if (examplesLoading) {
            repeat(3) { JSkeleton(Modifier.fillMaxWidth().height(52.dp), radius = 26.dp) }
        } else {
            examples.forEach { ex ->
                Row(Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).tappable { text = ex.text }.padding(horizontal = 20.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                    JText(ex.ref, t.labelM, c.onSurfaceSubtle, Modifier.weight(1f))
                    JArabic(ex.text, t.arabicQuranM, c.onSurface)
                }
            }
        }
        SectionTitle("Recent")
        Row(Modifier.fillMaxWidth().clip(SquircleShape(26.dp)).background(c.bgSurfaceVariant).padding(horizontal = 20.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            JText("Yesterday", t.labelM, c.onSurfaceSubtle, Modifier.weight(1f))
            JArabic(examples.firstOrNull()?.text ?: "", t.arabicTitle, c.onSurface)
        }
    }
}

private data class NahwRoleExplanation(val en: String, val ar: String, val short: String)

private val NAHW_ROLE_EXPLANATIONS: Map<String, NahwRoleExplanation> = mapOf(
    "mubtada" to NahwRoleExplanation("Subject of a nominal sentence", "مبتدأ", "Subject"),
    "khabar" to NahwRoleExplanation("Predicate of a nominal sentence", "خبر", "Predicate"),
    "fa'il" to NahwRoleExplanation("Doer of the verb", "فاعل", "Subject"),
    "maf'ul_bih" to NahwRoleExplanation("Object of the verb", "مفعول به", "Object"),
    "na't" to NahwRoleExplanation("Adjective describing a noun", "نعت", "Adjective"),
    "hal" to NahwRoleExplanation("State or circumstance", "حال", "State"),
    "mudaf_ilayh" to NahwRoleExplanation("Second part of a possessive phrase", "مضاف إليه", "Possessive"),
    "jar_majrur" to NahwRoleExplanation("Preposition and its object", "جار ومجرور", "Prepositional phrase"),
    "harf" to NahwRoleExplanation("Particle", "حرف", "Particle"),
    "ism_inna" to NahwRoleExplanation("Subject after inna and sisters", "اسم إنّ", "Inna subject"),
    "khabar_inna" to NahwRoleExplanation("Predicate after inna and sisters", "خبر إنّ", "Inna predicate"),
    "ism_kana" to NahwRoleExplanation("Subject after kana and sisters", "اسم كان", "Kana subject"),
    "khabar_kana" to NahwRoleExplanation("Predicate after kana and sisters", "خبر كان", "Kana predicate"),
    "taabi'" to NahwRoleExplanation("Follower in grammatical role", "تابع", "Follower"),
    "maf'ul_mutlaq" to NahwRoleExplanation("Absolute object for emphasis", "مفعول مطلق", "Emphasis object"),
    "maf'ul_fih" to NahwRoleExplanation("Time or place of action", "مفعول فيه", "Time/place"),
    "maf'ul_liajlih" to NahwRoleExplanation("Reason for the action", "مفعول لأجله", "Reason"),
)

private fun nahwRoleExplanation(roleKey: String?): NahwRoleExplanation? {
    val key = (roleKey ?: "").lowercase()
    return NAHW_ROLE_EXPLANATIONS.entries.firstOrNull { key.contains(it.key) }?.value
}

private fun irabDisplay(irab: String?): String? {
    val raw = irab?.trim()?.takeIf { it.isNotBlank() } ?: return null
    val label = when {
        raw.contains("مرفوع") -> "Nominative"
        raw.contains("منصوب") -> "Accusative"
        raw.contains("مجرور") -> "Genitive"
        raw.contains("مجزوم") -> "Jussive"
        else -> return raw
    }
    return "$label ($raw)"
}

private fun roleKeyToGrammarRole(roleKey: String?, c: JawharColors): GrammarRole {
    val key = (roleKey ?: "").lowercase()
    return when {
        key.contains("mubtada") -> GrammarRole.Mubtada
        key.contains("khabar") -> GrammarRole.Khabar
        key.contains("na't") || key.contains("nat") || key.contains("naat") -> GrammarRole.Nat
        key.contains("mudaf") -> GrammarRole.Mudaf
        key.contains("fa'il") || key.contains("fail") || key.contains("فاعل") -> GrammarRole.Faail
        key.contains("maf'ul") || key.contains("maful") || key.contains("مفعول") -> GrammarRole.Maful
        key.contains("harf") || key.contains("jar") -> GrammarRole.Harf
        else -> GrammarRole.Harf
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun NahwResultScreen() {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val parseResult = remember { nahwDisplay(nav.currentArg) }
    val tokens = parseResult?.tokens ?: emptyList()
    val hasError = parseResult == null || tokens.isEmpty()
    val forest = remember(parseResult) {
        if (parseResult == null) emptyList()
        else buildNahwForest(tokens, parseResult.surahNumber, parseResult.ayahNumber)
    }
    var selected by remember { mutableStateOf<Int?>(null) }

    Page(title = "Nahw Parser", right = JI.More, overlay = {
        val s = selected
        if (s != null && s < tokens.size) {
            val tok = tokens[s]
            val explanation = nahwRoleExplanation(tok.role_key)
            val role = roleKeyToGrammarRole(tok.role_key, c)
            JBottomSheet(onDismiss = { selected = null }, visible = true) {
                Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    JTag(explanation?.short ?: tok.role_en, background = role.color(c).copy(alpha = 0.14f), color = role.color(c), height = 28.dp)
                    JArabic(tok.text_uthmani, t.arabicWordL, c.onSurface)
                    if (explanation != null) {
                        JText(explanation.en, t.bodyM, c.onSurfaceVariant, textAlign = TextAlign.Center)
                        JText(explanation.ar, t.bodyM, c.onSurfaceSubtle, textAlign = TextAlign.Center)
                    }
                    JCard(Modifier.fillMaxWidth(), padding = 16.dp) {
                        val friendlyRows = buildList {
                            add("Role" to (explanation?.short ?: tok.role_en))
                            irabDisplay(tok.irab)?.let { add("I'rab" to it) }
                            tok.pos_tag?.let { add("Part of speech" to (posLabel(it) ?: it)) }
                            tok.lemma?.let { add("Lemma" to it) }
                        }
                        friendlyRows.forEach { (label, value) ->
                            Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                                JText(label, t.labelM, c.onSurfaceSubtle)
                                JText(value, t.titleS, c.onSurface)
                            }
                        }
                        JText("Advanced details", t.labelM, c.onSurfaceSubtle, Modifier.padding(top = 8.dp, bottom = 4.dp))
                        val rawRows = buildList {
                            add("Role (AR)" to (tok.role_ar ?: "—"))
                            add("Role key" to tok.role_key)
                            add("Dep. type" to (tok.dep_type ?: "—"))
                            add("I'rab (raw)" to (tok.irab ?: "—"))
                            add("Head index" to (tok.head_index?.toString() ?: "—"))
                            add("Sentence" to (tok.sentence_index?.toString() ?: "—"))
                            tok.features?.takeIf { it.isNotBlank() }?.let { add("Features" to it) }
                        }
                        rawRows.forEach { (label, value) ->
                            Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween) {
                                JText(label, t.labelM, c.onSurfaceSubtle)
                                JText(value, t.bodyS, c.onSurfaceVariant)
                            }
                        }
                    }
                    TwoButtons("Ask the tutor", { selected = null; nav.go(Dest.TutorChat) }, "Done", { selected = null })
                }
            }
        }
    }) {
        if (hasError) {
            StateScreen(
                JI.WifiOff,
                c.errorContainer,
                c.error,
                parseResult?.let { "No annotations" } ?: "No data",
                parseResult?.message ?: "The sentence could not be parsed. Try an example verse.",
                "Try again",
                onPrimary = { nav.back() },
                back = true,
            )
        } else {
            val isCorpus = parseResult.source == "corpus"
            if (isCorpus) {
                JTag(nahwResultLabel(parseResult.source), background = c.successContainer, color = c.onSurface)
            } else {
                JInfoCard(
                    nahwResultLabel(parseResult.source),
                    "This sentence was parsed automatically by ${humanizeNahwParser(parseResult.source)}. Verify important grammar before relying on it.",
                    tone = JTone.Neutral,
                    icon = JI.Info,
                )
            }
            if (parseResult.surahNumber != null && parseResult.ayahNumber != null) {
                JText("Ayah ${parseResult.surahNumber}:${parseResult.ayahNumber}", t.labelM, c.onSurfaceSubtle)
            }
            if (forest.isNotEmpty()) {
                NahwTreeCard(
                    sentences = forest,
                    selectedPosition = selected?.let { tokens.getOrNull(it)?.position },
                    onSelect = { position ->
                        selected = tokens.indexOfFirst { it.position == position }.takeIf { it >= 0 }
                    },
                )
            }
            JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 16.dp) {
                CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
                    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        tokens.forEachIndexed { i, tok ->
                            val role = roleKeyToGrammarRole(tok.role_key, c)
                            JWordChip(tok.text_uthmani, role, selected = selected == i, onClick = { selected = i })
                        }
                    }
                }
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                tokens.forEach { tok ->
                    val role = roleKeyToGrammarRole(tok.role_key, c)
                    val label = nahwRoleExplanation(tok.role_key)?.short ?: tok.role_en
                    JTag(label, background = role.color(c).copy(alpha = 0.14f), color = role.color(c), height = 28.dp)
                }
            }
            JText("Tap any word above to see its full grammatical breakdown.", t.bodyS, c.onSurfaceVariant)
        }
    }
}

@Composable
private fun NahwTreeCard(
    sentences: List<NahwSentence>,
    selectedPosition: Int?,
    onSelect: (Int) -> Unit,
) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val lineColor = c.outlineVariant
    JCard(Modifier.fillMaxWidth(), radius = 34.dp, padding = 16.dp) {
        JText("DEPENDENCY TREE", t.labelS, c.onSurfaceSubtle)
        JText("Branches run from each head word to the words that depend on it.", t.bodyS, c.onSurfaceVariant)
        Spacer(Modifier.height(4.dp))
        sentences.forEachIndexed { i, sentence ->
            if (sentences.size > 1) {
                JText("Sentence ${i + 1}", t.labelM, c.onSurfaceSubtle, Modifier.padding(top = 8.dp, bottom = 2.dp))
            }
            sentence.roots.forEach { root ->
                NahwBranch(root, selectedPosition, onSelect, lineColor)
            }
        }
        JText("Tap a word in the tree or below for its full breakdown.", t.bodyS, c.onSurfaceSubtle)
    }
}

@Composable
private fun NahwBranch(
    node: NahwNode,
    selectedPosition: Int?,
    onSelect: (Int) -> Unit,
    lineColor: Color,
) {
    NahwNodeRow(node, selectedPosition, onSelect)
    if (node.children.isNotEmpty()) {
        Column(
            Modifier
                .padding(start = 10.dp)
                .drawBehind {
                    drawLine(
                        color = lineColor,
                        start = Offset(0f, 0f),
                        end = Offset(0f, size.height),
                        strokeWidth = 1.dp.toPx(),
                    )
                }
                .padding(start = 12.dp),
        ) {
            node.children.forEach { child -> NahwBranch(child, selectedPosition, onSelect, lineColor) }
        }
    }
}

@Composable
private fun NahwNodeRow(
    node: NahwNode,
    selectedPosition: Int?,
    onSelect: (Int) -> Unit,
) {
    val c = Jawhar.colors
    val t = Jawhar.type
    val role = roleKeyToGrammarRole(node.token.role_key, c)
    val selected = node.token.position == selectedPosition
    Row(
        Modifier
            .fillMaxWidth()
            .clip(SquircleShape(14.dp))
            .background(if (selected) role.color(c).copy(alpha = 0.12f) else Color.Transparent)
            .tappable { onSelect(node.token.position) }
            .padding(horizontal = 8.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Box(Modifier.size(8.dp).clip(CircleShape).background(role.color(c)))
        JArabic(node.token.text_uthmani, t.arabicWordL, c.onSurface)
        JText(
            nahwRoleExplanation(node.token.role_key)?.short ?: node.token.role_en,
            t.labelM,
            c.onSurfaceVariant,
            Modifier.weight(1f),
        )
        node.crossVerse?.let { head ->
            JTag("→ ${head.surah}:${head.ayah}", background = c.infoContainer, color = c.info, height = 22.dp)
        }
    }
}
