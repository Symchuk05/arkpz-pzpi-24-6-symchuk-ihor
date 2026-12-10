package ua.orbitlab.mobile.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import kotlin.math.max
import ua.orbitlab.mobile.data.net.BalancePointDto
import ua.orbitlab.mobile.ui.theme.BalanceConsumption
import ua.orbitlab.mobile.ui.theme.BalanceGeneration

private fun shortPeriod(value: String): String {
    val time = value.substringAfter(' ', "")
    return if (time.length >= 5) time.take(5) else value
}

/**
 * Стислий графік балансу: дві лінії (генерація і споживання) та підпис меж.
 * Значення беруться з GET /api/analytics/balance.
 */
@Composable
fun BalanceChart(
    points: List<BalancePointDto>,
    modifier: Modifier = Modifier,
) {
    val textMeasurer = rememberTextMeasurer()
    val gridColor = MaterialTheme.colorScheme.outline.copy(alpha = 0.6f)
    val labelColor = MaterialTheme.colorScheme.onSurfaceVariant
    val labelStyle = MaterialTheme.typography.labelSmall.copy(color = labelColor)

    val maxValue = max(
        points.maxOfOrNull { it.generationW } ?: 0.0,
        points.maxOfOrNull { it.consumptionW } ?: 0.0,
    ).coerceAtLeast(0.1)

    Column(modifier.fillMaxWidth()) {
        ChartLegend()
        Spacer(Modifier.height(8.dp))
        if (points.isEmpty()) {
            Text(
                "Даних для графіка ще немає.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(vertical = 24.dp),
            )
            return@Column
        }
        Canvas(
            Modifier
                .fillMaxWidth()
                .height(150.dp),
        ) {
            val leftPad = 4.dp.toPx()
            val rightPad = 4.dp.toPx()
            val topPad = 8.dp.toPx()
            val bottomPad = 20.dp.toPx()
            val chartWidth = size.width - leftPad - rightPad
            val chartHeight = size.height - topPad - bottomPad

            val yFor = { value: Double ->
                topPad + (chartHeight * (1.0 - (value / maxValue))).toFloat()
            }
            val xFor = { index: Int ->
                if (points.size == 1) leftPad + chartWidth / 2f
                else leftPad + chartWidth * index / (points.size - 1).toFloat()
            }

            for (line in 0..3) {
                val y = topPad + chartHeight * line / 3f
                drawLine(gridColor, Offset(leftPad, y), Offset(size.width - rightPad, y), 1f)
            }

            fun pathFor(values: List<Double>, color: Color, fill: Boolean) {
                if (values.isEmpty()) return
                val path = Path()
                values.forEachIndexed { index, value ->
                    val x = xFor(index)
                    val y = yFor(value)
                    if (index == 0) path.moveTo(x, y) else path.lineTo(x, y)
                }
                if (fill) {
                    val area = Path().apply {
                        addPath(path)
                        lineTo(xFor(values.lastIndex), topPad + chartHeight)
                        lineTo(xFor(0), topPad + chartHeight)
                        close()
                    }
                    drawPath(area, color.copy(alpha = 0.10f))
                }
                drawPath(path, color, style = Stroke(width = 2.dp.toPx()))
            }

            pathFor(points.map { it.generationW }, BalanceGeneration, fill = true)
            pathFor(points.map { it.consumptionW }, BalanceConsumption, fill = false)
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = androidx.compose.foundation.layout.Arrangement.SpaceBetween) {
            Text(shortPeriod(points.first().period), style = labelStyle)
            Text("пік ${"%.1f".format(maxValue)} Вт", style = labelStyle)
            Text(shortPeriod(points.last().period), style = labelStyle)
        }
    }
}
