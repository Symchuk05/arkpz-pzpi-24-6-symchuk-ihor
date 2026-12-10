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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.outlined.QrCodeScanner
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.components.AppScaffold
import ua.orbitlab.mobile.ui.components.ErrorBanner
import ua.orbitlab.mobile.ui.components.LoadingRow
import ua.orbitlab.mobile.ui.components.SectionCard
import ua.orbitlab.mobile.ui.components.StatusPill
import ua.orbitlab.mobile.ui.theme.BalanceGeneration
import ua.orbitlab.mobile.ui.theme.BalanceDeficit

@Composable
fun MockupListScreen(
    vm: OrbitViewModel,
    onOpenMockup: (Int) -> Unit,
    onScan: () -> Unit,
    onSettings: () -> Unit,
) {
    AppScaffold(
        title = "Макети",
        actions = {
            IconButton(onClick = { vm.loadMockups() }) {
                Icon(Icons.Outlined.Refresh, contentDescription = "Оновити список")
            }
            IconButton(onClick = onSettings) {
                Icon(Icons.Outlined.Settings, contentDescription = "Налаштування")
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
            item {
                Text(
                    "Оберіть макет у списку або відскануйте QR-код на корпусі.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            item {
                Button(
                    onClick = onScan,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(52.dp),
                ) {
                    Icon(Icons.Outlined.QrCodeScanner, contentDescription = null)
                    Spacer(Modifier.width(10.dp))
                    Text("Сканувати QR макета")
                }
            }
            vm.mockupsError?.let { item { ErrorBanner(it) } }
            if (vm.isLoadingMockups) {
                item { LoadingRow("Завантаження макетів...") }
            }
            if (!vm.isLoadingMockups && vm.mockups.isEmpty() && vm.mockupsError == null) {
                item {
                    Text(
                        "Сервер не повернув жодного макета. Додайте макет у вебклієнті.",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
            }
            items(vm.mockups, key = { it.id }) { mockup ->
                SectionCard(
                    modifier = Modifier.clickable { onOpenMockup(mockup.id) },
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text(mockup.name, style = MaterialTheme.typography.titleMedium)
                            Spacer(Modifier.height(4.dp))
                            Text(
                                mockup.serialNumber,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            if (mockup.location.isNotBlank()) {
                                Spacer(Modifier.height(2.dp))
                                Text(
                                    mockup.location,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                        StatusPill(
                            if (mockup.isActive) "активний" else "вимкнений",
                            if (mockup.isActive) BalanceGeneration else BalanceDeficit,
                        )
                        Spacer(Modifier.width(8.dp))
                        Icon(
                            Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
            item {
                Spacer(Modifier.height(8.dp))
                OutlinedButton(
                    onClick = { vm.logout() },
                    modifier = Modifier.fillMaxWidth(),
                ) { Text("Вийти з облікового запису") }
            }
        }
    }
}
