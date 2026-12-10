package ua.orbitlab.mobile.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

private val Amber = Color(0xFFE8A33D)
private val AmberDeep = Color(0xFFB4761E)
private val Ink = Color(0xFF12151A)
private val Paper = Color(0xFFF7F4EF)
private val SurfaceLight = Color(0xFFFFFFFF)
private val MutedLight = Color(0xFF6C675F)
private val LineLight = Color(0xFFE2DCD2)

private val DarkSurface = Color(0xFF1B1F26)
private val DarkSurfaceHigh = Color(0xFF232830)
private val DarkText = Color(0xFFEDEAE3)
private val DarkMuted = Color(0xFFA6A199)
private val DarkLine = Color(0xFF333A44)

val BalanceGeneration = Color(0xFF2E7D6E)
val BalanceConsumption = Color(0xFFC2603D)
val BalanceDeficit = Color(0xFF9C3B2E)

private val LightScheme = lightColorScheme(
    primary = AmberDeep,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFF6E2C2),
    onPrimaryContainer = Color(0xFF4A2F05),
    secondary = Color(0xFF2F5D5A),
    onSecondary = Color.White,
    background = Paper,
    onBackground = Ink,
    surface = SurfaceLight,
    onSurface = Ink,
    surfaceVariant = Color(0xFFEFEAE1),
    onSurfaceVariant = MutedLight,
    outline = LineLight,
    error = Color(0xFFA3342A),
    onError = Color.White,
)

private val DarkScheme = darkColorScheme(
    primary = Amber,
    onPrimary = Color(0xFF231804),
    primaryContainer = Color(0xFF3A2A10),
    onPrimaryContainer = Color(0xFFF6DFB8),
    secondary = Color(0xFF8FC4BE),
    onSecondary = Color(0xFF04201E),
    background = Ink,
    onBackground = DarkText,
    surface = DarkSurface,
    onSurface = DarkText,
    surfaceVariant = DarkSurfaceHigh,
    onSurfaceVariant = DarkMuted,
    outline = DarkLine,
    error = Color(0xFFE0877B),
    onError = Color(0xFF2A0B07),
)

private val BaseTypography = Typography()

private val AppTypography = Typography(
    displaySmall = BaseTypography.displaySmall.copy(fontWeight = FontWeight.SemiBold),
    headlineMedium = BaseTypography.headlineMedium.copy(fontWeight = FontWeight.SemiBold),
    headlineSmall = BaseTypography.headlineSmall.copy(fontWeight = FontWeight.SemiBold),
    titleLarge = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.SemiBold,
        fontSize = 22.sp,
        lineHeight = 28.sp,
    ),
    titleMedium = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 17.sp,
        lineHeight = 24.sp,
    ),
    titleSmall = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 15.sp,
        lineHeight = 20.sp,
    ),
    bodyLarge = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Normal,
        fontSize = 16.sp,
        lineHeight = 24.sp,
    ),
    bodyMedium = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Normal,
        fontSize = 15.sp,
        lineHeight = 22.sp,
    ),
    bodySmall = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
    ),
    labelLarge = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 15.sp,
        lineHeight = 20.sp,
    ),
    labelMedium = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 13.sp,
        lineHeight = 18.sp,
    ),
    labelSmall = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 16.sp,
    ),
)

@Composable
fun OrbitLabTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkScheme else LightScheme,
        typography = AppTypography,
        content = content,
    )
}
