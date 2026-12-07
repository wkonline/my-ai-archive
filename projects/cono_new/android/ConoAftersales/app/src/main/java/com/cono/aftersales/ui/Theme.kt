package com.cono.aftersales.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color

private val LightColors = lightColorScheme(
    primary = Color(0xFF0198FD),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD6EEFF),
    onPrimaryContainer = Color(0xFF00344F),
    secondary = Color(0xFF4A6572),
    tertiary = Color(0xFF2E7D32),
    background = Color(0xFFF5F7FA),
    surface = Color.White,
    surfaceVariant = Color(0xFFEDF1F5),
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFF7CC7FF),
    onPrimary = Color(0xFF00344F),
    primaryContainer = Color(0xFF004C6E),
    onPrimaryContainer = Color(0xFFD6EEFF),
    background = Color(0xFF0F1418),
    surface = Color(0xFF171D22),
    surfaceVariant = Color(0xFF222A30),
)

@Composable
fun ConoTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) DarkColors else LightColors,
        content = content,
    )
}

val ConoGradient = Brush.linearGradient(listOf(Color(0xFF0198FD), Color(0xFF0066CC)))
