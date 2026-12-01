package com.meher.jawhar.design

import androidx.compose.foundation.background
import androidx.compose.foundation.shape.CornerBasedShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.kyant.backdrop.Backdrop
import com.kyant.backdrop.drawBackdrop
import com.kyant.backdrop.effects.blur
import com.kyant.backdrop.effects.lens
import com.kyant.backdrop.effects.vibrancy
import com.kyant.backdrop.highlight.Highlight
import com.kyant.backdrop.highlight.HighlightStyle
import com.kyant.backdrop.isRenderEffectSupported
import com.kyant.backdrop.isRuntimeShaderSupported
import com.kyant.backdrop.shadow.Shadow

@Immutable
data class JawharGlassConfig(
    val blurDp: Float = 6f,
    val refractionHeightDp: Float = 16f,
    val refractionAmountDp: Float = 24f,
    val tintOpacity: Float = 0.35f,
    val depthEffect: Boolean = true,
    val chromaticAberration: Boolean = true,
)

val LocalBackdrop = compositionLocalOf<Backdrop?> { null }
val LocalLiquidGlassEnabled = compositionLocalOf { true }
val LocalGlassConfig = compositionLocalOf { JawharGlassConfig() }

@Composable
fun isLiquidGlassActive(): Boolean =
    LocalBackdrop.current != null &&
        LocalLiquidGlassEnabled.current &&
        !JawharMotion.reduced &&
        isRenderEffectSupported()

@Composable
fun Modifier.jawharGlass(
    shape: Shape,
    fallbackShape: Shape = shape,
    tintColor: Color = Jawhar.colors.bgSurface,
    fallbackAlpha: Float = 0.92f,
    minGlassAlpha: Float = 0f,
    glassAlphaOverride: Float? = null,
    lensEnabled: Boolean = true,
    shadowElevation: Dp = 14.dp,
): Modifier {
    val backdrop = LocalBackdrop.current
    val isDark = Jawhar.colors.isDark
    val enabled = LocalLiquidGlassEnabled.current && !JawharMotion.reduced
    if (backdrop == null || !enabled || !isRenderEffectSupported()) {
        return this
            .softShadow(fallbackShape, shadowElevation, 0.3f)
            .clip(fallbackShape)
            .background(tintColor.copy(alpha = fallbackAlpha))
    }

    val config = LocalGlassConfig.current
    val effectiveAlpha = (glassAlphaOverride ?: config.tintOpacity).coerceIn(minGlassAlpha, 0.95f)
    val useRuntimeShader = isRuntimeShaderSupported()
    val canLens = lensEnabled && useRuntimeShader && shape is CornerBasedShape
    val highlightColor = Color.White.copy(alpha = if (isDark) 0.36f else 0.72f)
    val highlightStyle = if (useRuntimeShader) {
        HighlightStyle.Default(color = highlightColor)
    } else {
        HighlightStyle.Plain(color = highlightColor)
    }

    return this.drawBackdrop(
        backdrop = backdrop,
        shape = { shape },
        effects = {
            vibrancy()
            val blurPx = config.blurDp.dp.toPx()
            if (blurPx > 0.25f) {
                blur(blurPx)
            }
            if (canLens) {
                val heightPx = config.refractionHeightDp.dp.toPx()
                val amountPx = config.refractionAmountDp.dp.toPx()
                if (heightPx > 0.25f && amountPx > 0.25f) {
                    lens(
                        refractionHeight = heightPx,
                        refractionAmount = amountPx,
                        depthEffect = config.depthEffect,
                        chromaticAberration = config.chromaticAberration,
                    )
                }
            }
        },
        highlight = {
            Highlight(
                width = 0.75.dp,
                alpha = if (isDark) 0.55f else 0.85f,
                style = highlightStyle,
            )
        },
        shadow = {
            Shadow(
                radius = shadowElevation,
                color = ShadowTint.copy(alpha = if (isDark) 0.38f else 0.16f),
            )
        },
        onDrawSurface = {
            drawRect(tintColor.copy(alpha = effectiveAlpha))
        },
    )
}
