package ua.orbitlab.mobile.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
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
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Add
import androidx.compose.material.icons.outlined.Bluetooth
import androidx.compose.material.icons.outlined.QrCode2
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import ua.orbitlab.mobile.data.net.ExperimentDto
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.components.AppScaffold
import ua.orbitlab.mobile.ui.components.DividerLine
import ua.orbitlab.mobile.ui.components.ErrorBanner
import ua.orbitlab.mobile.ui.components.InfoRow
import ua.orbitlab.mobile.ui.components.LoadingRow
import ua.orbitlab.mobile.ui.components.SectionCard
import ua.orbitlab.mobile.ui.components.StatusPill
import ua.orbitlab.mobile.ui.theme.BalanceDeficit
import ua.orbitlab.mobile.ui.theme.BalanceGeneration

@Composable
fun MockupDetailScreen(
    vm: OrbitViewModel,
    onOpenExperiment: (Int) -> Unit,
    onShowQr: () -> Unit,
    onBle: () -> Unit,
    onBack: () -> Unit,
) {
    val mockup = vm.selectedMockup
    var showForm by remember { mutableStateOf(false) }

    AppScaffold(
        title = mockup?.name ?: "Макет",
        onBack = onBack,
        actions = {
            androidx.compose.material3.IconButton(onClick = onShowQr) {
                Icon(Icons.Outlined.QrCode2, contentDescription = "QR макета")
            }
            androidx.compose.material3.IconButton(onClick = onBle) {
                Icon(Icons.Outlined.Bluetooth, contentDescription = "Bluetooth макета")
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
            vm.mockupError?.let { item { ErrorBanner(it) } }
            if (vm.isLoadingMockup) item { LoadingRow("Завантаження макета...") }

            item {
                SectionCard {
                    InfoRow("Назва", mockup?.name ?: "-", emphasize = true)
                    InfoRow("Серійний номер", mockup?.serialNumber ?: "-")
                    InfoRow("Ревізія плати", mockup?.boardRevision?.ifBlank { "-" } ?: "-")
                    InfoRow("Розташування", mockup?.location?.ifBlank { "-" } ?: "-")
                    Spacer(Modifier.height(6.dp))
                    DividerLine()
                    Spacer(Modifier.height(10.dp))
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick = onShowQr, modifier = Modifier.weight(1f)) {
                            Icon(Icons.Outlined.QrCode2, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("QR")
                        }
                        OutlinedButton(onClick = onBle, modifier = Modifier.weight(1f)) {
                            Icon(Icons.Outlined.Bluetooth, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Bluetooth")
                        }
                    }
                }
            }

            item {
                SectionCard {
                    Text("Канали вимірювань", style = MaterialTheme.typography.titleSmall)
                    Spacer(Modifier.height(8.dp))
                    if (vm.channels.isEmpty()) {
                        Text(
                            "Каналів не налаштовано.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        vm.channels.forEach { channel ->
                            Row(
                                Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 5.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Column(Modifier.weight(1f)) {
                                    Text(channel.code, style = MaterialTheme.typography.bodyMedium)
                                    Text(
                                        "${kindLabel(channel.kind)}, ${channel.unit}",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    )
                                }
                                StatusPill(
                                    channel.status.ifBlank { "немає даних" },
                                    if (channel.status == "ok") BalanceGeneration else BalanceDeficit,
                                )
                            }
                        }
                    }
                }
            }

            item {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("Серії експериментів", style = MaterialTheme.typography.titleMedium)
                    TextButton(onClick = { showForm = !showForm }) {
                        Icon(Icons.Outlined.Add, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(4.dp))
                        Text(if (showForm) "Згорнути" else "Нова серія")
                    }
                }
            }

            if (showForm) {
                item {
                    NewSeriesForm(
                        vm = vm,
                        onCreated = { id ->
                            showForm = false
                            onOpenExperiment(id)
                        },
                    )
                }
            }

            if (vm.experiments.isEmpty() && !vm.isLoadingMockup) {
                item {
                    Text(
                        "Серій ще немає. Створіть першу серію для цього макета.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }

            items(vm.experiments, key = { it.id }) { experiment ->
                ExperimentRow(experiment = experiment, onClick = { onOpenExperiment(experiment.id) })
            }
        }
    }
}

@Composable
private fun ExperimentRow(experiment: ExperimentDto, onClick: () -> Unit) {
    val tone = when (experiment.status) {
        "running" -> BalanceGeneration
        "finished" -> MaterialTheme.colorScheme.onSurfaceVariant
        "paused" -> BalanceDeficit
        else -> MaterialTheme.colorScheme.primary
    }
    SectionCard(modifier = Modifier.clickable { onClick() }) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(experiment.title, style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(4.dp))
                Text(
                    "Ліміти: ${experiment.limitCurrentA} А, ${experiment.limitTempC} °C, " +
                        "дефіцит ${experiment.limitDeficitPct} %",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Spacer(Modifier.width(8.dp))
            StatusPill(statusLabel(experiment.status), tone)
        }
    }
}

@Composable
private fun NewSeriesForm(vm: OrbitViewModel, onCreated: (Int) -> Unit) {
    var title by remember { mutableStateOf("") }
    var profileId by remember { mutableStateOf(vm.profiles.firstOrNull()?.id ?: 0) }
    var current by remember { mutableStateOf("0.6") }
    var temp by remember { mutableStateOf("55") }
    var deficit by remember { mutableStateOf("35") }

    SectionCard {
        Text("Нова серія", style = MaterialTheme.typography.titleSmall)
        Spacer(Modifier.height(10.dp))
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Назва серії") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(10.dp))
        Text("Профіль джерела", style = MaterialTheme.typography.labelMedium)
        Spacer(Modifier.height(6.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            vm.profiles.forEach { profile ->
                FilterChip(
                    selected = profileId == profile.id,
                    onClick = { profileId = profile.id },
                    label = { Text(profile.name) },
                )
            }
        }
        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = current,
                onValueChange = { current = it },
                label = { Text("Струм, А") },
                singleLine = true,
                modifier = Modifier.weight(1f),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            )
            OutlinedTextField(
                value = temp,
                onValueChange = { temp = it },
                label = { Text("Темп., °C") },
                singleLine = true,
                modifier = Modifier.weight(1f),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            )
            OutlinedTextField(
                value = deficit,
                onValueChange = { deficit = it },
                label = { Text("Дефіцит, %") },
                singleLine = true,
                modifier = Modifier.weight(1f),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
            )
        }
        Spacer(Modifier.height(12.dp))
        Button(
            onClick = {
                val mockup = vm.selectedMockup ?: return@Button
                val fallbackTitle = "Серія ${mockup.serialNumber}"
                vm.createExperiment(
                    mockupId = mockup.id,
                    profileId = profileId,
                    title = title.trim().ifBlank { fallbackTitle },
                    limitCurrentA = current.toDoubleOrNull() ?: 0.6,
                    limitTempC = temp.toDoubleOrNull() ?: 55.0,
                    limitDeficitPct = deficit.toDoubleOrNull() ?: 35.0,
                    onCreated = onCreated,
                )
            },
            enabled = !vm.isSeriesBusy && vm.profiles.isNotEmpty(),
            modifier = Modifier.fillMaxWidth(),
        ) { Text(if (vm.isSeriesBusy) "Створення..." else "Створити серію") }
    }
}

fun statusLabel(status: String): String = when (status) {
    "planned" -> "заплановано"
    "running" -> "виконується"
    "paused" -> "пауза"
    "finished" -> "завершено"
    else -> status
}

fun kindLabel(kind: String): String = when (kind) {
    "current" -> "струм"
    "temperature" -> "температура"
    "led_load" -> "LED-навантаження"
    else -> kind
}
