package ua.orbitlab.mobile.ui.screens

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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Bluetooth
import androidx.compose.material.icons.outlined.CameraAlt
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Pause
import androidx.compose.material.icons.outlined.PlayArrow
import androidx.compose.material.icons.outlined.Stop
import androidx.compose.material.icons.outlined.Upload
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.components.AppScaffold
import ua.orbitlab.mobile.ui.components.BalanceChart
import ua.orbitlab.mobile.ui.components.DividerLine
import ua.orbitlab.mobile.ui.components.ErrorBanner
import ua.orbitlab.mobile.ui.components.InfoRow
import ua.orbitlab.mobile.ui.components.SectionCard
import ua.orbitlab.mobile.ui.components.StatusPill
import ua.orbitlab.mobile.ui.theme.BalanceConsumption
import ua.orbitlab.mobile.ui.theme.BalanceDeficit
import ua.orbitlab.mobile.ui.theme.BalanceGeneration
import java.util.Locale

@Composable
fun SeriesScreen(
    vm: OrbitViewModel,
    experimentId: Int,
    onTakePhoto: () -> Unit,
    onBle: () -> Unit,
    onBack: () -> Unit,
) {
    LaunchedEffect(experimentId) {
        if (vm.experiment?.id != experimentId) vm.openExperiment(experimentId)
        vm.startPolling()
    }
    DisposableEffect(experimentId) {
        onDispose {
            vm.stopPolling()
            vm.stopSimulator()
        }
    }

    val experiment = vm.experiment
    val draft = vm.draft
    val status = experiment?.status ?: "planned"
    val paused = draft?.paused == true
    val pending = draft?.pending?.size ?: 0

    AppScaffold(
        title = experiment?.title ?: "Серія",
        onBack = onBack,
        actions = {
            androidx.compose.material3.IconButton(onClick = onBle) {
                Icon(Icons.Outlined.Bluetooth, contentDescription = "Bluetooth")
            }
        },
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            vm.seriesError?.let { item { ErrorBanner(it) } }
            vm.message?.let { msg ->
                item {
                    SectionCard {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                msg.text,
                                style = MaterialTheme.typography.bodyMedium,
                                color = if (msg.isError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.weight(1f),
                            )
                            androidx.compose.material3.TextButton(onClick = { vm.clearMessage() }) {
                                Text("OK")
                            }
                        }
                    }
                }
            }

            item {
                SectionCard {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(
                                vm.selectedMockup?.name ?: "Макет",
                                style = MaterialTheme.typography.titleSmall,
                            )
                            Text(
                                vm.selectedMockup?.serialNumber ?: "",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        StatusPill(
                            if (paused) "локальна пауза" else statusLabel(status),
                            when {
                                paused -> BalanceDeficit
                                status == "running" -> BalanceGeneration
                                status == "finished" -> MaterialTheme.colorScheme.onSurfaceVariant
                                else -> MaterialTheme.colorScheme.primary
                            },
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    DividerLine()
                    Spacer(Modifier.height(10.dp))
                    InfoRow("Струм, ліміт", "${experiment?.limitCurrentA ?: 0.0} А")
                    InfoRow("Температура, ліміт", "${experiment?.limitTempC ?: 0.0} °C")
                    InfoRow("Дефіцит, ліміт", "${experiment?.limitDeficitPct ?: 0.0} %")
                }
            }

            item {
                SectionCard {
                    Text("Баланс енергії", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(10.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        MetricTile(
                            label = "Генерація, Вт·год",
                            value = format(vm.balance?.generationWh ?: 0.0),
                            color = BalanceGeneration,
                            modifier = Modifier.weight(1f),
                        )
                        MetricTile(
                            label = "Споживання, Вт·год",
                            value = format(vm.balance?.consumptionWh ?: 0.0),
                            color = BalanceConsumption,
                            modifier = Modifier.weight(1f),
                        )
                        MetricTile(
                            label = "Дефіцит, %",
                            value = format(vm.balance?.deficitPct ?: 0.0),
                            color = BalanceDeficit,
                            modifier = Modifier.weight(1f),
                        )
                    }
                    Spacer(Modifier.height(14.dp))
                    BalanceChart(points = vm.balance?.points.orEmpty())
                }
            }

            item {
                SectionCard {
                    Text("Керування серією", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(10.dp))
                    if (status == "planned") {
                        Button(
                            onClick = { vm.startSeries() },
                            enabled = !vm.isSeriesBusy,
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(48.dp),
                        ) {
                            Icon(Icons.Outlined.PlayArrow, contentDescription = null)
                            Spacer(Modifier.width(8.dp))
                            Text("Старт серії")
                        }
                    } else if (status == "running") {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(
                                onClick = { if (paused) vm.resumeFromPause() else vm.pauseLocally() },
                                modifier = Modifier
                                    .weight(1f)
                                    .height(48.dp),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = MaterialTheme.colorScheme.secondary,
                                ),
                            ) {
                                Icon(Icons.Outlined.Pause, contentDescription = null)
                                Spacer(Modifier.width(8.dp))
                                Text(if (paused) "Продовжити" else "Пауза")
                            }
                            Button(
                                onClick = { vm.finishSeries() },
                                enabled = !vm.isSeriesBusy,
                                modifier = Modifier
                                    .weight(1f)
                                    .height(48.dp),
                                colors = ButtonDefaults.buttonColors(
                                    containerColor = MaterialTheme.colorScheme.error,
                                ),
                            ) {
                                Icon(Icons.Outlined.Stop, contentDescription = null)
                                Spacer(Modifier.width(8.dp))
                                Text("Фініш")
                            }
                        }
                    } else {
                        Text(
                            "Серію завершено. Доступні фото, нотатка та пояснення.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }

                    if (paused || pending > 0) {
                        Spacer(Modifier.height(10.dp))
                        SectionCard {
                            Text(
                                if (paused) {
                                    "Локальна пауза: нові виміри не відправляються, вони в чернетці."
                                } else {
                                    "У чернетці $pending вимірів, які чекають відправлення."
                                },
                                style = MaterialTheme.typography.bodySmall,
                            )
                            Spacer(Modifier.height(8.dp))
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                OutlinedButton(
                                    onClick = { vm.sendPendingNow() },
                                    modifier = Modifier.weight(1f),
                                ) {
                                    Icon(Icons.Outlined.Upload, contentDescription = null, modifier = Modifier.size(18.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Надіслати ($pending)")
                                }
                                OutlinedButton(
                                    onClick = { if (paused) vm.resumeFromPause() },
                                    modifier = Modifier.weight(1f),
                                    enabled = paused,
                                ) { Text("Зняти паузу") }
                            }
                        }
                    }
                }
            }

            item {
                SectionCard {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Демонстраційна телеметрія", style = MaterialTheme.typography.titleSmall)
                            Text(
                                "Синтетичні виміри кожні 5 с, пакетами по 3.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Switch(
                            checked = vm.simulatorOn,
                            onCheckedChange = { on ->
                                if (on) vm.startSimulator() else vm.stopSimulator()
                            },
                            enabled = status == "running",
                        )
                    }
                    Spacer(Modifier.height(6.dp))
                    InfoRow("Надіслано вимірів", vm.sentCount.toString())
                    InfoRow("Останній дефіцит", "${format(vm.balance?.deficitPct ?: 0.0)} %")
                }
            }

            item {
                SectionCard {
                    Text("Показники серії", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(8.dp))
                    val summary = vm.summary
                    InfoRow("Вибірок", (summary?.samples ?: 0).toString())
                    InfoRow("Середній струм", "${format(summary?.avgCurrentA ?: 0.0)} А")
                    InfoRow("Максимальна температура", "${format(summary?.maxTempC ?: 0.0)} °C")
                    InfoRow("Середнє LED-навантаження", "${format(summary?.avgLedW ?: 0.0)} Вт")
                }
            }

            item {
                SectionCard {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text("Фото стану", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                        Text(
                            "${draft?.photos?.size ?: 0} шт.",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "PNG/JPEG зберігається в застосунку; факт фото додається в нотатку серії.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(10.dp))
                    Button(onClick = onTakePhoto, modifier = Modifier.fillMaxWidth()) {
                        Icon(Icons.Outlined.CameraAlt, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Зробити фото")
                    }
                    val photos = draft?.photos.orEmpty()
                    if (photos.isNotEmpty()) {
                        Spacer(Modifier.height(10.dp))
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            items(photos) { path ->
                                AsyncImage(
                                    model = java.io.File(path),
                                    contentDescription = "Фото стану",
                                    contentScale = ContentScale.Crop,
                                    modifier = Modifier
                                        .size(96.dp)
                                        .background(
                                            MaterialTheme.colorScheme.surfaceVariant,
                                            RoundedCornerShape(10.dp),
                                        ),
                                )
                            }
                        }
                    }
                }
            }

            item {
                SectionCard {
                    Text("Нотатка серії", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(8.dp))
                    OutlinedTextField(
                        value = vm.noteText,
                        onValueChange = { vm.noteText = it },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(120.dp),
                        placeholder = { Text("Спостереження, умови, фото стану") },
                    )
                    Spacer(Modifier.height(8.dp))
                    Button(onClick = { vm.saveNote() }, modifier = Modifier.fillMaxWidth()) {
                        Text("Зберегти нотатку")
                    }
                }
            }

            item {
                SectionCard {
                    Text("Пояснення дефіциту", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(8.dp))
                    val explanation = vm.explanation
                    if (explanation != null) {
                        Text(explanation.summary, style = MaterialTheme.typography.bodyMedium)
                        if (explanation.factors.isNotEmpty()) {
                            Spacer(Modifier.height(8.dp))
                            explanation.factors.forEach { factor ->
                                Row(Modifier.padding(vertical = 2.dp)) {
                                    Box(
                                        Modifier
                                            .padding(top = 7.dp, end = 8.dp)
                                            .size(5.dp)
                                            .background(MaterialTheme.colorScheme.primary, RoundedCornerShape(50)),
                                    )
                                    Text(factor, style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                        Spacer(Modifier.height(4.dp))
                        Text(
                            "Джерело: ${if (explanation.provider == "llm") "LLM" else "правила"}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        Text(
                            "Сервер пояснить, чому виник дефіцит, на основі профілю та вимірів.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    OutlinedButton(
                        onClick = { vm.explain() },
                        modifier = Modifier.fillMaxWidth(),
                        enabled = !vm.isExplaining,
                    ) {
                        Icon(Icons.Outlined.Info, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text(if (vm.isExplaining) "Аналіз..." else "Пояснити дефіцит")
                    }
                }
            }

            item {
                OutlinedButton(onClick = onBle, modifier = Modifier.fillMaxWidth()) {
                    Icon(Icons.Outlined.Bluetooth, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Bluetooth-макет і вибір тесту")
                }
            }
        }
    }
}

@Composable
private fun MetricTile(
    label: String,
    value: String,
    color: Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier
            .background(color.copy(alpha = 0.10f), RoundedCornerShape(10.dp))
            .padding(10.dp),
    ) {
        Text(
            label,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(4.dp))
        Text(value, style = MaterialTheme.typography.titleMedium, color = color)
    }
}

private fun format(value: Double): String = String.format(Locale.US, "%.2f", value)
