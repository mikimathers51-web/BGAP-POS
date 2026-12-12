package id.bgap.pos.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable

private val BgapColors = lightColorScheme(
    primary = BgapBlue,
    secondary = BgapAccent,
    background = BgapBackground,
    surface = androidx.compose.ui.graphics.Color.White
)

@Composable
fun BgapTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = BgapColors, content = content)
}
