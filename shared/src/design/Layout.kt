package com.meher.jawhar.design

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.kyant.backdrop.backdrops.layerBackdrop
import com.kyant.backdrop.backdrops.rememberLayerBackdrop

enum class JTab(val label: String, val icon: JI) {
    Home("Home", JI.Home),
    Learn("Learn", JI.Learn),
    Quran("Quran", JI.Quran),
    Tutor("Tutor", JI.Tutor),
    Profile("Profile", JI.User),
}

@Composable
fun JFloatingNav(selected: JTab, onSelect: (JTab) -> Unit, modifier: Modifier = Modifier) {
    val c = Jawhar.colors
    val glassActive = isLiquidGlassActive()
    Row(
        modifier
            .fillMaxWidth()
            .height(68.dp)
            .jawharGlass(
                shape = CapsuleShape,
                tintColor = c.bgSurface,
                fallbackAlpha = 0.94f,
                shadowElevation = 16.dp,
            )
            .padding(horizontal = 8.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        JTab.values().forEach { tab ->
            val on = tab == selected
            val animatedTabBg by animateColorAsState(
                targetValue = if (on) c.primaryContainer.copy(alpha = if (glassActive) 0.52f else 1f) else Color.Transparent,
                animationSpec = motion(JawharMotion.effectsDefault()),
            )
            val animatedTint by animateColorAsState(
                targetValue = if (on) c.onPrimaryContainer else c.onSurfaceVariant,
                animationSpec = motion(JawharMotion.effectsDefault()),
            )
            val tabScale by animateFloatAsState(
                targetValue = if (on) 1.05f else 1f,
                animationSpec = motion(JawharMotion.spatialDefault<Float>()),
            )
            Column(
                Modifier
                    .weight(1f)
                    .height(56.dp)
                    .clip(CapsuleShape)
                    .background(animatedTabBg)
                    .tappable { onSelect(tab) }
                    .graphicsLayer {
                        scaleX = tabScale
                        scaleY = tabScale
                    },
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(3.dp, Alignment.CenterVertically),
            ) {
                JIcon(tab.icon, size = 22.dp, tint = animatedTint)
                JText(tab.label, Jawhar.type.labelM, animatedTint)
            }
        }
    }
}

@Composable
fun JScrim(onClick: () -> Unit = {}) {
    Box(Modifier.fillMaxSize().background(Jawhar.colors.scrim).tappable(onClick = onClick))
}

@Composable
fun JDialog(
    title: String,
    body: String,
    confirm: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
    cancel: String? = "Cancel",
    icon: JI = JI.Logout,
    destructive: Boolean = false,
) {
    val c = Jawhar.colors
    Box(modifier.fillMaxSize()) {
        JScrim(onDismiss)
        Column(
            Modifier
                .align(Alignment.Center)
                .width(312.dp)
                .jawharGlass(
                    shape = RoundedCornerShape(34.dp),
                    fallbackShape = SquircleShape(34.dp),
                    tintColor = c.bgSurface,
                    fallbackAlpha = 1f,
                    minGlassAlpha = 0.78f,
                    shadowElevation = 24.dp,
                )
                .padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Box(
                Modifier.size(48.dp).clip(CircleShape).background(if (destructive) c.errorContainer else c.primaryContainer),
                contentAlignment = Alignment.Center,
            ) {
                JIcon(icon, size = 24.dp, tint = if (destructive) c.error else c.onPrimaryContainer)
            }
            JText(title, Jawhar.type.headlineS, c.onSurface)
            JText(body, Jawhar.type.bodyM, c.onSurfaceVariant)
            Row(Modifier.fillMaxWidth().padding(top = 8.dp), horizontalArrangement = Arrangement.End, verticalAlignment = Alignment.CenterVertically) {
                if (cancel != null) {
                    JText(cancel, Jawhar.type.labelL, c.primary, Modifier.tappable(onClick = onDismiss))
                    Spacer(Modifier.width(28.dp))
                }
                JText(confirm, Jawhar.type.labelL, if (destructive) c.error else c.primary, Modifier.tappable(onClick = onConfirm))
            }
        }
    }
}

@Composable
fun JBottomSheet(
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
    visible: Boolean = true,
    content: @Composable ColumnScope.() -> Unit,
) {
    val c = Jawhar.colors
    BoxWithConstraints(modifier.fillMaxSize()) {
        val tallest = maxHeight * 0.88f
        AnimatedVisibility(
            visible = visible,
            enter = fadeIn(animationSpec = motion(JawharMotion.effectsDefault())),
            exit = fadeOut(animationSpec = motion(JawharMotion.effectsFast())),
        ) {
            JScrim(onDismiss)
        }
        AnimatedVisibility(
            visible = visible,
            modifier = Modifier.align(Alignment.BottomCenter),
            enter = slideInVertically(animationSpec = motion(JawharMotion.spatialSlow())) { h -> h } +
                fadeIn(animationSpec = motion(JawharMotion.effectsDefault())),
            exit = slideOutVertically(animationSpec = motion(JawharMotion.spatialFast())) { h -> h } +
                fadeOut(animationSpec = motion(JawharMotion.effectsFast())),
        ) {
            Column(
                Modifier
                    .fillMaxWidth()
                    .heightIn(max = tallest)
                    .jawharGlass(
                        shape = RoundedCornerShape(topStart = 40.dp, topEnd = 40.dp),
                        fallbackShape = SquircleTop(48.dp),
                        tintColor = c.bgSurface,
                        fallbackAlpha = 1f,
                        minGlassAlpha = 0.78f,
                        shadowElevation = 24.dp,
                    )
                    .verticalScroll(rememberScrollState())
                    .padding(start = 24.dp, end = 24.dp, top = 10.dp, bottom = 24.dp + LocalBottomInset.current),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                Box(Modifier.size(40.dp, 5.dp).clip(CapsuleShape).background(c.outline))
                content()
            }
        }
    }
}

@Composable
fun JScreen(
    modifier: Modifier = Modifier,
    background: Color = Jawhar.colors.bgBase,
    onBack: (() -> Unit)? = null,
    backIcon: JI = JI.Back,
    rightIcon: JI? = null,
    onRight: () -> Unit = {},
    title: String? = null,
    tab: JTab? = null,
    onTab: (JTab) -> Unit = {},
    cta: (@Composable () -> Unit)? = null,
    scroll: Boolean = true,
    scrollState: androidx.compose.foundation.ScrollState? = null,
    spacing: Dp = 16.dp,
    topSpace: Dp = 68.dp,
    horizontalPadding: Dp = 24.dp,
    overlay: (@Composable BoxScope.() -> Unit)? = null,
    listState: LazyListState? = null,
    list: (LazyListScope.() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit = {},
) {
    val top = LocalTopInset.current
    val extraBottom = (LocalBottomInset.current - 24.dp).coerceAtLeast(0.dp)
    val hasBottom = tab != null || cta != null
    val backdrop = rememberLayerBackdrop()
    val glassActive = LocalLiquidGlassEnabled.current && !JawharMotion.reduced && com.kyant.backdrop.isRenderEffectSupported()
    Box(modifier.fillMaxSize().background(background)) {
        Box(Modifier.fillMaxSize().layerBackdrop(backdrop).background(background)) {
            val base = Modifier.fillMaxSize()
            if (list != null) LazyColumn(
                base,
                state = listState ?: rememberLazyListState(),
                contentPadding = PaddingValues(
                    start = horizontalPadding,
                    top = top + topSpace,
                    end = horizontalPadding,
                    bottom = (if (hasBottom) 120.dp else 32.dp) + spacing,
                ),
                verticalArrangement = Arrangement.spacedBy(spacing),
                content = list,
            ) else Column(
                (if (scroll) base.verticalScroll(scrollState ?: rememberScrollState()) else base).padding(horizontal = horizontalPadding),
                verticalArrangement = Arrangement.spacedBy(spacing),
            ) {
                Spacer(Modifier.height((top + topSpace - spacing).coerceAtLeast(0.dp)))
                content()
                Spacer(Modifier.height(if (hasBottom) 120.dp else 32.dp))
            }
        }
        if (hasBottom && !glassActive) {
            Box(
                Modifier
                    .align(Alignment.BottomCenter)
                    .fillMaxWidth()
                    .height(150.dp)
                    .background(Brush.verticalGradient(0f to Color.Transparent, 0.5f to background, 1f to background)),
            )
        }
        CompositionLocalProvider(LocalBackdrop provides backdrop) {
            if (tab != null) {
                Box(Modifier.align(Alignment.BottomCenter).padding(start = 24.dp, end = 24.dp, bottom = 22.dp + extraBottom)) {
                    JFloatingNav(tab, onTab)
                }
            }
            if (cta != null) {
                Box(Modifier.align(Alignment.BottomCenter).padding(start = 24.dp, end = 24.dp, bottom = 22.dp + extraBottom)) {
                    cta()
                }
            }
            Box(Modifier.fillMaxWidth().padding(top = top + 8.dp, start = 16.dp, end = 16.dp)) {
                if (onBack != null) JFloatingButton(backIcon, onBack, Modifier.align(Alignment.CenterStart))
                if (title != null) JGlassPill(title, Modifier.align(Alignment.Center))
                if (rightIcon != null) JFloatingButton(rightIcon, onRight, Modifier.align(Alignment.CenterEnd))
            }
            if (overlay != null) overlay()
        }
    }
}
