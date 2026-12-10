package ua.orbitlab.mobile.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import ua.orbitlab.mobile.data.SessionStore
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.components.AppScaffold
import ua.orbitlab.mobile.ui.components.InfoRow
import ua.orbitlab.mobile.ui.components.SectionCard

@Composable
fun SettingsScreen(vm: OrbitViewModel, onBack: () -> Unit) {
    var baseUrl by rememberSaveable { mutableStateOf(vm.baseUrlInput) }
    var saved by rememberSaveable { mutableStateOf(false) }
    val theme = vm.sessionState.theme

    AppScaffold(title = "Налаштування", onBack = onBack) { padding ->
        Column(
            Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            SectionCard {
                Text("Обліковий запис", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(8.dp))
                InfoRow("Пошта", vm.user?.email?.ifBlank { vm.sessionState.email } ?: vm.sessionState.email)
                InfoRow("Ім'я", vm.user?.fullName?.ifBlank { "-" } ?: vm.sessionState.displayName.ifBlank { "-" })
                InfoRow("Роль", vm.user?.role ?: "-")
            }

            SectionCard {
                Text("Адреса API", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(
                    value = baseUrl,
                    onValueChange = {
                        baseUrl = it
                        saved = false
                    },
                    label = { Text("Base URL") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                    supportingText = {
                        Text("Емулятор: http://10.0.2.2:8000/  Телефон: http://192.168.x.x:8000/")
                    },
                )
                Spacer(Modifier.height(8.dp))
                Button(
                    onClick = {
                        vm.saveBaseUrlAndReload(baseUrl)
                        saved = true
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) { Text(if (saved) "Збережено, список оновлено" else "Зберегти адресу") }
                Spacer(Modifier.height(6.dp))
                Text(
                    "Після зміни адреси застосунок перевіряє з'єднання через GET /health.",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            SectionCard {
                Text("Тема", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    ThemeChip("Системна", SessionStore.THEME_SYSTEM, theme) { vm.setTheme(it) }
                    ThemeChip("Світла", SessionStore.THEME_LIGHT, theme) { vm.setTheme(it) }
                    ThemeChip("Темна", SessionStore.THEME_DARK, theme) { vm.setTheme(it) }
                }
            }

            SectionCard {
                Text("Bluetooth-макет", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(8.dp))
                Text(
                    "Сервіс ${ua.orbitlab.mobile.ble.BleContract.SERVICE}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    "Characteristic серії ${ua.orbitlab.mobile.ble.BleContract.CHAR_SERIAL}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(6.dp))
                Text(
                    "Пристрій шукається за префіксом назви ${ua.orbitlab.mobile.ble.BleContract.DEVICE_NAME_PREFIX}.",
                    style = MaterialTheme.typography.bodySmall,
                )
            }

            SectionCard {
                Text("Про застосунок", style = MaterialTheme.typography.titleSmall)
                Spacer(Modifier.height(6.dp))
                InfoRow("Версія", "1.0.0")
                InfoRow("minSdk", "26")
                InfoRow("Сервер", vm.sessionState.baseUrl)
            }

            OutlinedButton(
                onClick = { vm.logout() },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Вийти з облікового запису") }
        }
    }
}

@Composable
private fun ThemeChip(
    label: String,
    value: String,
    current: String,
    onPick: (String) -> Unit,
) {
    FilterChip(
        selected = current == value,
        onClick = { onPick(value) },
        label = { Text(label) },
    )
}
