package ua.orbitlab.mobile.ui.screens

import android.Manifest
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import ua.orbitlab.mobile.ble.BleState
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.components.ErrorBanner
import ua.orbitlab.mobile.ui.components.InfoRow
import ua.orbitlab.mobile.ui.components.SectionCard
import ua.orbitlab.mobile.ui.components.StatusPill
import ua.orbitlab.mobile.ui.theme.BalanceDeficit
import ua.orbitlab.mobile.ui.theme.BalanceGeneration

@Composable
fun BleScreen(vm: OrbitViewModel, onBack: () -> Unit) {
    val devices by vm.ble.devices.collectAsStateWithLifecycle()
    val state by vm.ble.state.collectAsStateWithLifecycle()
    val status by vm.ble.status.collectAsStateWithLifecycle()

    var permissionsGranted by remember { mutableStateOf(vm.ble.hasPermissions()) }
    var error by remember { mutableStateOf<String?>(null) }

    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions(),
    ) { result ->
        permissionsGranted = result.values.all { it } && vm.ble.hasPermissions()
        if (!permissionsGranted) {
            error = "Без дозволу Bluetooth пошук макета неможливий."
        }
    }

    LaunchedEffect(Unit) {
        if (!permissionsGranted) {
            val permissions = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                arrayOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
            } else {
                arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)
            }
            permissionLauncher.launch(permissions)
        }
    }

    val experiment = vm.experiment
    val stateText = when (state) {
        BleState.IDLE -> "очікування"
        BleState.SCANNING -> "сканування"
        BleState.CONNECTING -> "підключення"
        BleState.CONNECTED -> "підключено"
        BleState.DISCONNECTED -> "відключено"
        BleState.ERROR -> "помилка"
    }
    val stateTone = when (state) {
        BleState.CONNECTED -> BalanceGeneration
        BleState.ERROR -> MaterialTheme.colorScheme.error
        else -> MaterialTheme.colorScheme.primary
    }

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .systemBarsPadding()
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Text("Bluetooth-макет", style = MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(6.dp))
            Text(
                "Пошук ESP32 за назвою ${ua.orbitlab.mobile.ble.BleContract.DEVICE_NAME_PREFIX}* " +
                    "та сервісом вибору тесту.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        item {
            SectionCard {
                InfoRow("Стан", stateText)
                if (status.isNotBlank()) {
                    Spacer(Modifier.height(6.dp))
                    Text(status, style = MaterialTheme.typography.bodySmall)
                }
                Spacer(Modifier.height(10.dp))
                Row {
                    StatusPill(stateText, stateTone)
                    Spacer(Modifier.height(0.dp))
                }
                Spacer(Modifier.height(12.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = {
                            error = null
                            if (!permissionsGranted) {
                                permissionLauncher.launch(
                                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                                        arrayOf(
                                            Manifest.permission.BLUETOOTH_SCAN,
                                            Manifest.permission.BLUETOOTH_CONNECT,
                                        )
                                    } else {
                                        arrayOf(Manifest.permission.ACCESS_FINE_LOCATION)
                                    },
                                )
                            } else if (!vm.ble.isSupported) {
                                error = "Пристрій не підтримує Bluetooth Low Energy."
                            } else if (!vm.ble.isEnabled) {
                                error = "Увімкніть Bluetooth у системних налаштуваннях."
                            } else {
                                vm.startBleScan()
                            }
                        },
                        modifier = Modifier.weight(1f),
                        enabled = state != BleState.SCANNING,
                    ) { Text(if (state == BleState.SCANNING) "Пошук..." else "Сканувати") }

                    OutlinedButton(
                        onClick = { vm.stopBleScan() },
                        modifier = Modifier.weight(1f),
                        enabled = state == BleState.SCANNING,
                    ) { Text("Стоп") }
                }
            }
        }

        error?.let { item { ErrorBanner(it) } }

        if (devices.isEmpty() && state == BleState.SCANNING) {
            item {
                Text(
                    "Шукаю макети поблизу. Переконайтеся, що ESP32 увімкнений.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }

        items(devices, key = { it.address }) { device ->
            SectionCard(modifier = Modifier.clickable {
                error = null
                vm.connectDevice(device.address)
            }) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text(device.name, style = MaterialTheme.typography.titleSmall)
                        Text(
                            "${device.address}, ${device.rssi} дБм",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    StatusPill("підключити", MaterialTheme.colorScheme.primary)
                }
            }
        }

        item {
            SectionCard {
                Text("Передати серію в макет", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                Text(
                    if (experiment != null) {
                        "Поточна серія: ${experiment.title} (EXP-${experiment.id})"
                    } else {
                        "Серію не відкрито. Відкрийте серію, щоб передати її номер у макет."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(10.dp))
                Button(
                    onClick = { vm.sendExperimentToDevice() },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = state == BleState.CONNECTED && experiment != null,
                ) { Text("Записати номер серії в макет") }
                Spacer(Modifier.height(6.dp))
                OutlinedButton(
                    onClick = { vm.disconnectDevice() },
                    modifier = Modifier.fillMaxWidth(),
                    enabled = state == BleState.CONNECTED || state == BleState.CONNECTING,
                ) { Text("Відключитися") }
            }
        }

        item {
            TextButton(onClick = onBack, modifier = Modifier.fillMaxWidth()) {
                Text("Повернутися")
            }
        }
    }
}
