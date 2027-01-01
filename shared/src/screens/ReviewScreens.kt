package com.meher.jawhar.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.meher.jawhar.data.LocalApi
import com.meher.jawhar.data.posLabel
import com.meher.jawhar.data.api.SrsCardDto
import com.meher.jawhar.data.api.DeckDto
import com.meher.jawhar.data.api.DeckDetailResponseDto
import com.meher.jawhar.data.api.deckDetail
import com.meher.jawhar.data.api.provisionStarterDeck
import com.meher.jawhar.data.api.deleteDeck
import com.meher.jawhar.data.api.getDecks
import com.meher.jawhar.data.api.srsCaps
import com.meher.jawhar.data.api.srsDue
import com.meher.jawhar.data.api.srsReview
import com.meher.jawhar.data.api.srsSuspend
import com.meher.jawhar.data.api.srsUndo
import com.meher.jawhar.design.*
import com.meher.jawhar.nav.Dest
import com.meher.jawhar.nav.LocalNav
import com.meher.jawhar.nav.LocalSession
import kotlinx.coroutines.launch

@Composable
fun FlashcardScreen(showBack: Boolean = false) {
    val nav = LocalNav.current
    val api = LocalApi.current
    val st = LocalSession.current.review
    val c = Jawhar.colors
    val t = Jawhar.type
    val scope = rememberCoroutineScope()
    val deckId = remember { nav.currentArg as? Int }

    LaunchedEffect(deckId) {
        st.loading = true
        try {
            st.enter(api.srsDue(deckId), showBack)
            val caps = api.srsCaps()
            st.capRemainingNew = caps.new_cards_remaining_today
            st.capMessage = if (caps.new_cards_remaining_today <= 0) "Daily new cards limit reached. Review cards are still available." else null
        } catch (_: Exception) {
        } finally {
            st.loading = false
        }
    }

    val total = st.queue.size
    val card = st.card

    Page(
        backIcon = JI.Close,
        title = if (st.loading) "…" else "${st.index + 1} / $total",
        right = JI.More,
        scroll = false,
        cta = {
            when {
                st.loading -> JSkeleton(Modifier.fillMaxWidth().height(56.dp), radius = 30.dp)
                card == null -> JButton("Done", { nav.reset(Dest.Home) })
                !st.back -> Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    st.capMessage?.let { JText(it, t.bodyS, c.onSurfaceVariant) }
                    JButton("Show answer", { st.reveal() })
                }
                else -> Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        JRating.values().forEach { r ->
                            JRatingButton(r, {
                                val cardId = card.id
                                val rating = r.ordinal + 1
                                if (st.index + 1 >= total) {
                                    nav.go(Dest.ReviewDone)
                                } else {
                                    st.advance()
                                }
                                scope.launch {
                                    try {
                                        val res = api.srsReview(cardId, rating)
                                        st.recordReview(res.review_log_id)
                                    } catch (_: Exception) {
                                    }
                                }
                            }, Modifier.weight(1f))
                        }
                    }
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        JButton(
                            "Undo last review",
                            {
                                val reviewId = st.lastReviewLogId ?: return@JButton
                                scope.launch {
                                    try {
                                        api.srsUndo(reviewId)
                                        st.markUndone()
                                    } catch (_: Exception) {
                                    }
                                }
                            },
                            Modifier.weight(1f),
                            JButtonStyle.Tonal,
                            enabled = st.undoAvailable && st.lastReviewLogId != null,
                            height = 44.dp,
                        )
                        JButton(
                            "Suspend card",
                            {
                                val cardId = card.id
                                scope.launch {
                                    try {
                                        api.srsSuspend(cardId)
                                        st.suspendCurrent(cardId)
                                        if (st.index + 1 >= total) nav.go(Dest.ReviewDone) else st.advance()
                                    } catch (_: Exception) {
                                    }
                                }
                            },
                            Modifier.weight(1f),
                            JButtonStyle.Neutral,
                            height = 44.dp,
                        )
                    }
                }
            }
        },
    ) {
        if (st.loading) {
            JSkeleton(Modifier.fillMaxWidth().height(520.dp), radius = 48.dp)
        } else if (card == null) {
            JCenterState(JI.Check, c.successContainer, c.success, "Queue empty", "All cards reviewed. Come back tomorrow!")
        } else {
            Box(
                Modifier.fillMaxWidth().height(520.dp).clip(SquircleShape(48.dp)).background(if (st.back) c.bgSurfaceVariant else c.primaryContainer)
                    .starOrnaments(c.primary, StarSpec(171.dp, 260.dp, 520.dp, 0.12f), StarSpec(330.dp, 500.dp, 240.dp, 0.1f))
                    .tappable { st.back = !st.back },
            ) {
                if (!st.back) {
                    Row(Modifier.fillMaxWidth().padding(24.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                        JTag(if (card.new_card) "New word" else "Review")
                        if (card.word_pos_tag != null) JTag(posLabel(card.word_pos_tag) ?: "—")
                    }
                    Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        JArabic(card.front, t.arabicWordXL, c.onPrimaryContainer)
                        if (card.transliteration != null) JText(card.transliteration, t.translit, c.onPrimaryContainer.copy(alpha = 0.8f))
                    }
                    Column(Modifier.align(Alignment.BottomCenter).padding(bottom = 32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        JIcon(JI.Refresh, size = 22.dp, tint = c.onPrimaryContainer.copy(alpha = 0.7f))
                        JText("Tap the card to reveal", t.labelM, c.onPrimaryContainer.copy(alpha = 0.8f))
                    }
                } else {
                    Column(Modifier.fillMaxSize().padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        JArabic(card.front, t.arabicWordL, c.onSurface)
                        JText(card.back, t.headlineM, c.onSurface)
                        Spacer(Modifier.height(6.dp))
                        listOf("Root" to (card.word_root ?: "—"), "Pattern" to (card.word_pattern ?: "—")).forEach { (a, b) ->
                            Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp)) {
                                JText(a, t.labelM, c.onSurfaceSubtle, Modifier.weight(1f))
                                JText(b, t.titleS, c.onSurface)
                            }
                        }
                        card.example_ayah_text?.let { ayah ->
                            val reference = listOfNotNull(
                                card.example_surah_number,
                                card.example_ayah_number,
                            ).joinToString(":")
                            if (reference.isNotEmpty()) {
                                JText(reference, t.labelS, c.onSurfaceSubtle)
                            }
                            JArabic(ayah, t.arabicLabel, c.onSurface)
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun ReviewCompleteScreen() {
    val nav = LocalNav.current
    val c = Jawhar.colors
    val t = Jawhar.type
    Page(back = false, cta = { JButton("Done", { nav.reset(Dest.Home) }) }) {
        Box(Modifier.fillMaxWidth().padding(top = 8.dp), contentAlignment = Alignment.Center) {
            Box(Modifier.size(330.dp).starOrnaments(c.accent, StarSpec(165.dp, 165.dp, 330.dp, 0.3f)), contentAlignment = Alignment.Center) {
                JProgressRing(0.87f, size = 168.dp) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        JText("87%", t.headlineL, c.onSurface)
                        JText("remembered", t.labelM, c.onSurfaceVariant)
                    }
                }
            }
        }
        BigTitle("Session complete", "You reviewed 15 cards in 5 minutes.", center = true)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(9.dp)) {
            JStatTile(JI.Cards, "15", "Reviewed", c.primaryContainer, c.onPrimaryContainer, Modifier.weight(1f))
            JStatTile(JI.Check, "13", "Good or Easy", c.successContainer, c.success, Modifier.weight(1f))
            JStatTile(JI.Refresh, "2", "To retry", c.accentContainer, c.onAccentContainer, Modifier.weight(1f))
        }
        JInfoCard("Next review tomorrow", "8 cards are scheduled for 8:00 AM. Keep your streak going.", tone = JTone.Info, icon = JI.Calendar)
    }
}

@Composable
fun VocabularyScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    var seg by remember { mutableStateOf(0) }
    var decks by remember { mutableStateOf<List<DeckDto>>(emptyList()) }
    var dueCount by remember { mutableStateOf(0) }
    var loading by remember { mutableStateOf(true) }

    LaunchedEffect(Unit) {
        try {
            var loaded = api.getDecks()
            if (loaded.isEmpty()) {
                try {
                    api.provisionStarterDeck()
                    loaded = api.getDecks()
                } catch (e: Exception) { }
            }
            decks = loaded
            dueCount = api.srsDue().size
        } catch (e: Exception) { } finally { loading = false }
    }

    Page(back = false, tab = JTab.Learn, right = JI.Search) {
        JText("Vocabulary", t.headlineL, c.onSurface)
        JSegmented(listOf("By frequency", "By root family"), seg, { seg = it })
        HeroCard(stars = listOf(StarSpec(340.dp, 10.dp, 160.dp, 0.26f)), radius = 30.dp, padding = 20.dp) {
            JText("DUE TODAY", t.labelS, c.accent)
            JText(if (loading) "… cards ready" else "$dueCount cards ready", t.headlineS, c.onPrimary)
            JButton("Start review", { nav.go(Dest.FlashFront) }, Modifier.padding(top = 12.dp).width(120.dp), JButtonStyle.Accent, height = 32.dp)
        }
        if (loading) {
            repeat(3) { JSkeleton(Modifier.fillMaxWidth().height(72.dp), radius = 28.dp) }
        } else {
            decks.forEach { d ->
                Row(
                    Modifier.fillMaxWidth().clip(SquircleShape(28.dp)).background(c.bgSurfaceVariant).tappable { nav.go(Dest.DeckDetail, d.id) }.padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(14.dp),
                ) {
                    Box(Modifier.size(44.dp).clip(SquircleShape(14.dp)).background(c.primaryContainer), contentAlignment = Alignment.Center) { JIcon(JI.Cards, size = 22.dp, tint = c.onPrimaryContainer) }
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        JText(d.name, t.titleM, c.onSurface)
                        JText("${d.card_count} cards", t.bodyS, c.onSurfaceVariant)
                    }
                    JTag("${d.due_count} due", background = if (d.due_count == 0) c.successContainer else c.accentContainer, color = if (d.due_count == 0) c.success else c.onAccentContainer, height = 28.dp)
                }
            }
        }
    }
}
 
@Composable
fun DeckDetailScreen() {
    val nav = LocalNav.current
    val api = LocalApi.current
    val c = Jawhar.colors
    val t = Jawhar.type
    val deckId = remember { nav.currentArg as? Int }
    val scope = rememberCoroutineScope()
    var detail by remember { mutableStateOf<DeckDetailResponseDto?>(null) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var deleting by remember { mutableStateOf(false) }

    LaunchedEffect(deckId) {
        if (deckId == null) {
            error = "No deck selected."
            loading = false
            return@LaunchedEffect
        }
        loading = true
        error = null
        try {
            detail = api.deckDetail(deckId)
        } catch (_: Exception) {
            error = "Could not load this deck."
        } finally {
            loading = false
        }
    }

    Page(
        title = detail?.name ?: "Deck",
        cta = {
            if (detail != null) {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    JButton("Review this deck", { nav.go(Dest.FlashFront, detail!!.id) }, enabled = detail!!.total_cards > 0)
                    JButton(
                        if (deleting) "Deleting..." else "Delete deck",
                        {
                            scope.launch {
                                deleting = true
                                try {
                                    api.deleteDeck(detail!!.id)
                                    nav.back()
                                } catch (_: Exception) {
                                    deleting = false
                                }
                            }
                        },
                        style = JButtonStyle.Neutral,
                        enabled = !deleting,
                    )
                }
            }
        },
    ) {
        when {
            loading -> repeat(4) { JSkeleton(Modifier.fillMaxWidth().height(72.dp), radius = 24.dp) }
            error != null || detail == null -> {
                JCenterState(JI.Alert, c.errorContainer, c.error, "Deck unavailable", error ?: "Could not load deck.")
                JButton("Back", { nav.back() }, Modifier.fillMaxWidth(), JButtonStyle.Tonal)
            }
            else -> {
                val d = detail!!
                HeroCard(color = c.primaryContainer, starColor = c.primary, stars = listOf(StarSpec(330.dp, 20.dp, 220.dp, 0.2f))) {
                    JText("${d.total_cards} cards", t.headlineM, c.onSurface)
                    JText("${d.counts.new} new · ${d.counts.learning} learning · ${d.counts.review} review · ${d.counts.graduated} graduated", t.bodyM, c.onSurfaceVariant)
                }
                SectionTitle("Cards")
                if (d.cards.isEmpty()) {
                    JText("No cards in this deck yet.", t.bodyM, c.onSurfaceVariant)
                } else {
                    d.cards.forEach { card ->
                        Row(
                            Modifier.fillMaxWidth().clip(SquircleShape(24.dp)).background(c.bgSurfaceVariant).padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(12.dp),
                        ) {
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                JText(card.back.ifBlank { card.front }, t.titleS, c.onSurface)
                                JText(card.front, t.bodyS, c.onSurfaceVariant)
                            }
                            JTag(card.state, background = c.bgSurface, color = c.onSurfaceVariant)
                        }
                    }
                }
            }
        }
    }
}
