package com.cono.aftersales.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** iOS 端 DesignSystem.swift 的 Compose 对应实现。 */
object IOS {
    val Accent = Color(0xFF0A73F2)
    val AccentSoft = Color(0x1F0A73F2)
    val Gradient = listOf(Color(0xFF0D5CEB), Color(0xFF1A9EFA))

    val Blue = Color(0xFF0A84FF)
    val Green = Color(0xFF34C759)
    val Orange = Color(0xFFFF9500)
    val Purple = Color(0xFFAF52DE)
    val Pink = Color(0xFFFF2D55)
    val Teal = Color(0xFF30B0C7)
    val Indigo = Color(0xFF5856D6)
    val Red = Color(0xFFFF3B30)
    val Gray = Color(0xFF8E8E93)

    val Corner = 18.dp
    val TileCorner = 15.dp
    val HeaderCorner = 22.dp
    val ButtonCorner = 13.dp

    val LargeTitle = TextStyle(fontSize = 34.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.37.sp)
    val NavTitle = TextStyle(fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
    val Headline = TextStyle(fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
    val Body = TextStyle(fontSize = 17.sp)
    val Subheadline = TextStyle(fontSize = 15.sp)
    val SubheadlineMedium = TextStyle(fontSize = 15.sp, fontWeight = FontWeight.Medium)
    val SubheadlineSemibold = TextStyle(fontSize = 15.sp, fontWeight = FontWeight.SemiBold)
    val Footnote = TextStyle(fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
    val Caption = TextStyle(fontSize = 12.sp)
    val CaptionMedium = TextStyle(fontSize = 12.sp, fontWeight = FontWeight.Medium)
    val Caption2 = TextStyle(fontSize = 11.sp)
}

private val LightColors = lightColorScheme(
    primary = IOS.Accent,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE7F0FE),
    onPrimaryContainer = Color(0xFF00344F),
    secondary = IOS.Gray,
    background = Color(0xFFF2F2F7),
    onBackground = Color.Black,
    surface = Color.White,
    onSurface = Color.Black,
    surfaceVariant = Color(0xFFF2F2F7),
    onSurfaceVariant = Color(0xFF8A8A8E),
    outline = Color(0xFFC7C7CC),
    outlineVariant = Color(0xFFE5E5EA),
    error = IOS.Red,
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF4C9AFF),
    onPrimary = Color.White,
    primaryContainer = Color(0xFF004C6E),
    onPrimaryContainer = Color(0xFFD6EEFF),
    background = Color.Black,
    onBackground = Color.White,
    surface = Color(0xFF1C1C1E),
    onSurface = Color.White,
    surfaceVariant = Color(0xFF2C2C2E),
    onSurfaceVariant = Color(0xFF98989F),
    outline = Color(0xFF3A3A3C),
    outlineVariant = Color(0xFF38383A),
    error = Color(0xFFFF453A),
)

@Composable
fun ConoTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) DarkColors else LightColors,
        content = content,
    )
}

val ConoGradient = Brush.linearGradient(colors = IOS.Gradient)

/** iOS PageBackground：顶部 10% 强调色渐变到系统分组背景。 */
@Composable
fun pageGradientBrush(): Brush = Brush.verticalGradient(
    colors = listOf(
        IOS.Accent.copy(alpha = 0.10f),
        MaterialTheme.colorScheme.background,
    )
)
