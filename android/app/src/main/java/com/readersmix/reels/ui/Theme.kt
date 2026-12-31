package com.readersmix.reels.ui

import androidx.compose.foundation.Canvas
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.sp
import com.readersmix.reels.R

val BrandGreen = Color(0xFF7FE35A)
val BrandGreenMid = Color(0xFF5EC93B)
val BrandGreenDark = Color(0xFF4BB42A)
val BgDark = Color(0xFF050805)
val BgDeepGreen = Color(0xFF0B1A0E)
val SurfaceCard = Color(0xFF101E13)
val SurfaceElevated = Color(0xFF16291A)
val BorderSubtle = Color(0xFF233E28)
val TextPrimary = Color(0xFFF2FAF3)
val TextSecondary = Color(0xFFA2BDA7)
val StatusError = Color(0xFFFF6B6B)
val StatusWarn = Color(0xFFFFD166)
val StatusInfo = Color(0xFF5EC9FF)

val CairoFamily = FontFamily(
    Font(R.font.cairo, FontWeight.Normal),
    Font(R.font.cairo, FontWeight.Medium),
    Font(R.font.cairo, FontWeight.SemiBold),
    Font(R.font.cairo, FontWeight.Bold)
)

private val ReadersMixColors = darkColorScheme(
    primary = BrandGreen,
    onPrimary = Color(0xFF061508),
    secondary = BrandGreenMid,
    onSecondary = Color(0xFF061508),
    background = BgDark,
    onBackground = TextPrimary,
    surface = SurfaceCard,
    onSurface = TextPrimary,
    surfaceVariant = SurfaceElevated,
    onSurfaceVariant = TextSecondary,
    outline = BorderSubtle,
    error = StatusError,
    onError = Color(0xFF1E0505)
)

private val ReadersMixTypography = Typography(
    headlineSmall = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Bold, fontSize = 22.sp),
    titleLarge = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Bold, fontSize = 19.sp),
    titleMedium = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Bold, fontSize = 16.sp),
    titleSmall = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.SemiBold, fontSize = 14.sp),
    bodyLarge = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Normal, fontSize = 15.sp),
    bodyMedium = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Normal, fontSize = 13.5.sp),
    bodySmall = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Normal, fontSize = 12.sp),
    labelLarge = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.Bold, fontSize = 14.sp),
    labelMedium = TextStyle(fontFamily = CairoFamily, fontWeight = FontWeight.SemiBold, fontSize = 12.sp)
)

@Composable
fun ReadersMixTheme(content: @Composable () -> Unit) {
    CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl, LocalContentColor provides TextPrimary) {
        MaterialTheme(
            colorScheme = ReadersMixColors,
            typography = ReadersMixTypography,
            content = content
        )
    }
}

@Composable
fun ReadersMixLogoMark(modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val cx = size.width / 2f
        val cy = size.height * 0.54f
        val rMax = size.minDimension * 0.44f
        drawCircle(
            color = BrandGreen,
            radius = rMax * 0.21f,
            center = Offset(cx, cy)
        )
        val r1 = rMax * 0.56f
        drawArc(
            color = BrandGreenMid,
            startAngle = 122f,
            sweepAngle = 296f,
            useCenter = false,
            topLeft = Offset(cx - r1, cy - r1),
            size = Size(r1 * 2f, r1 * 2f),
            style = Stroke(width = rMax * 0.16f, cap = StrokeCap.Butt)
        )
        val r2 = rMax * 0.92f
        drawArc(
            color = BrandGreenDark,
            startAngle = 122f,
            sweepAngle = 296f,
            useCenter = false,
            topLeft = Offset(cx - r2, cy - r2),
            size = Size(r2 * 2f, r2 * 2f),
            style = Stroke(width = rMax * 0.16f, cap = StrokeCap.Butt)
        )
    }
}
