package com.meher.jawhar.design

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineHeightStyle
import androidx.compose.ui.unit.sp
import com.meher.jawhar.resources.*
import org.jetbrains.compose.resources.Font

@Immutable
class JawharType(
    val displayL: TextStyle,
    val headlineL: TextStyle,
    val headlineM: TextStyle,
    val headlineS: TextStyle,
    val titleL: TextStyle,
    val titleM: TextStyle,
    val titleS: TextStyle,
    val bodyL: TextStyle,
    val bodyM: TextStyle,
    val bodyS: TextStyle,
    val labelL: TextStyle,
    val labelM: TextStyle,
    val labelS: TextStyle,
    val translit: TextStyle,
    val arabicQuranXL: TextStyle,
    val arabicQuranL: TextStyle,
    val arabicQuranM: TextStyle,
    val arabicWordXL: TextStyle,
    val arabicWordL: TextStyle,
    val arabicHeading: TextStyle,
    val arabicTitle: TextStyle,
    val arabicBody: TextStyle,
    val arabicLabel: TextStyle,
)

private val ArabicLineStyle = LineHeightStyle(
    alignment = LineHeightStyle.Alignment.Center,
    trim = LineHeightStyle.Trim.None,
)

/** Quran fonts draw kasra far below the baseline, so spare height is trimmed from the top only. */
private val QuranLineStyle = LineHeightStyle(
    alignment = LineHeightStyle.Alignment.Bottom,
    trim = LineHeightStyle.Trim.None,
)

fun buildJawharType(
    display: FontFamily,
    ui: FontFamily,
    translit: FontFamily,
    quran: FontFamily,
    wordBold: FontFamily,
    wordRegular: FontFamily,
    heading: FontFamily,
    arabicUi: FontFamily,
): JawharType {
    fun latin(family: FontFamily, weight: FontWeight, size: Int, line: Int, spacing: Float = 0f) = TextStyle(
        fontFamily = family,
        fontWeight = weight,
        fontSize = size.sp,
        lineHeight = line.sp,
        letterSpacing = spacing.sp,
    )

    fun arabic(family: FontFamily, weight: FontWeight, size: Int, line: Int, style: LineHeightStyle = ArabicLineStyle) = TextStyle(
        fontFamily = family,
        fontWeight = weight,
        fontSize = size.sp,
        lineHeight = line.sp,
        lineHeightStyle = style,
    )

    return JawharType(
        displayL = latin(display, FontWeight.SemiBold, 40, 48, -0.5f),
        headlineL = latin(display, FontWeight.SemiBold, 32, 40, -0.3f),
        headlineM = latin(display, FontWeight.SemiBold, 26, 32, -0.2f),
        headlineS = latin(display, FontWeight.SemiBold, 22, 28),
        titleL = latin(ui, FontWeight.Bold, 18, 26),
        titleM = latin(ui, FontWeight.SemiBold, 16, 24),
        titleS = latin(ui, FontWeight.SemiBold, 14, 20),
        bodyL = latin(ui, FontWeight.Normal, 16, 24),
        bodyM = latin(ui, FontWeight.Normal, 14, 22),
        bodyS = latin(ui, FontWeight.Normal, 12, 18),
        labelL = latin(ui, FontWeight.SemiBold, 14, 20, 0.1f),
        labelM = latin(ui, FontWeight.SemiBold, 12, 16, 0.3f),
        labelS = latin(ui, FontWeight.Bold, 10, 14, 0.8f),
        translit = TextStyle(fontFamily = translit, fontStyle = FontStyle.Italic, fontSize = 16.sp, lineHeight = 24.sp),
        arabicQuranXL = arabic(quran, FontWeight.Normal, 44, 92, QuranLineStyle),
        arabicQuranL = arabic(quran, FontWeight.Normal, 32, 67, QuranLineStyle),
        arabicQuranM = arabic(quran, FontWeight.Normal, 26, 54, QuranLineStyle),
        arabicWordXL = arabic(wordBold, FontWeight.Bold, 64, 96),
        arabicWordL = arabic(wordRegular, FontWeight.Normal, 40, 82, QuranLineStyle),
        arabicHeading = arabic(heading, FontWeight.Bold, 28, 44),
        arabicTitle = arabic(arabicUi, FontWeight.SemiBold, 18, 30),
        arabicBody = arabic(arabicUi, FontWeight.Normal, 15, 26),
        arabicLabel = arabic(arabicUi, FontWeight.Medium, 13, 22),
    )
}

enum class AppFont(val displayName: String, val description: String) {
    System("System", "Default device system font"),
    PlusJakartaSans("Plus Jakarta Sans", "Modern geometric sans-serif"),
    Amiri("Amiri", "Classical Arabic Naskh & serif"),
    Scheherazade("Scheherazade New", "Traditional Quranic Arabic typography"),
    NotoSans("Noto Sans", "Clean, high-legibility universal typography"),
    Serif("System Serif", "Classic editorial serif typography"),
}

val DefaultJawharType: JawharType = buildJawharType(
    display = FontFamily.Default,
    ui = FontFamily.Default,
    translit = FontFamily.Serif,
    quran = FontFamily.Serif,
    wordBold = FontFamily.Serif,
    wordRegular = FontFamily.Serif,
    heading = FontFamily.Default,
    arabicUi = FontFamily.Default,
)

@Composable
fun rememberJawharType(appFont: AppFont = AppFont.System): JawharType {
    val amiriQuran = FontFamily(Font(Res.font.amiri_quran_regular, FontWeight.Normal))
    val amiriBold = FontFamily(Font(Res.font.amiri_bold, FontWeight.Bold))
    val scheherazadeBold = FontFamily(Font(Res.font.scheherazade_new_bold, FontWeight.Bold))
    val scheherazadeRegular = FontFamily(Font(Res.font.scheherazade_new_regular, FontWeight.Normal))
    val newsreaderItalic = FontFamily(Font(Res.font.newsreader_italic, FontWeight.Normal, FontStyle.Italic))
    val frauncesSemiBold = FontFamily(Font(Res.font.fraunces_semibold, FontWeight.SemiBold))
    val plusJakarta = FontFamily(
        Font(Res.font.plus_jakarta_sans_regular, FontWeight.Normal),
        Font(Res.font.plus_jakarta_sans_medium, FontWeight.Medium),
        Font(Res.font.plus_jakarta_sans_semibold, FontWeight.SemiBold),
        Font(Res.font.plus_jakarta_sans_bold, FontWeight.Bold),
    )
    val notoSansArabic = FontFamily(
        Font(Res.font.noto_sans_arabic_regular, FontWeight.Normal),
        Font(Res.font.noto_sans_arabic_medium, FontWeight.Medium),
        Font(Res.font.noto_sans_arabic_semibold, FontWeight.SemiBold),
    )

    return when (appFont) {
        AppFont.System -> buildJawharType(
            display = FontFamily.Default,
            ui = FontFamily.Default,
            translit = FontFamily.Serif,
            quran = amiriQuran,
            wordBold = scheherazadeBold,
            wordRegular = scheherazadeRegular,
            heading = FontFamily.Default,
            arabicUi = FontFamily.Default,
        )
        AppFont.PlusJakartaSans -> buildJawharType(
            display = frauncesSemiBold,
            ui = plusJakarta,
            translit = newsreaderItalic,
            quran = amiriQuran,
            wordBold = scheherazadeBold,
            wordRegular = scheherazadeRegular,
            heading = amiriBold,
            arabicUi = notoSansArabic,
        )
        AppFont.Amiri -> buildJawharType(
            display = amiriBold,
            ui = amiriQuran,
            translit = newsreaderItalic,
            quran = amiriQuran,
            wordBold = amiriBold,
            wordRegular = amiriQuran,
            heading = amiriBold,
            arabicUi = amiriBold,
        )
        AppFont.Scheherazade -> buildJawharType(
            display = scheherazadeBold,
            ui = scheherazadeRegular,
            translit = newsreaderItalic,
            quran = scheherazadeRegular,
            wordBold = scheherazadeBold,
            wordRegular = scheherazadeRegular,
            heading = scheherazadeBold,
            arabicUi = scheherazadeRegular,
        )
        AppFont.NotoSans -> buildJawharType(
            display = notoSansArabic,
            ui = notoSansArabic,
            translit = newsreaderItalic,
            quran = amiriQuran,
            wordBold = scheherazadeBold,
            wordRegular = scheherazadeRegular,
            heading = notoSansArabic,
            arabicUi = notoSansArabic,
        )
        AppFont.Serif -> buildJawharType(
            display = FontFamily.Serif,
            ui = FontFamily.Serif,
            translit = newsreaderItalic,
            quran = amiriQuran,
            wordBold = scheherazadeBold,
            wordRegular = scheherazadeRegular,
            heading = FontFamily.Serif,
            arabicUi = FontFamily.Serif,
        )
    }
}
