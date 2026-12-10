package ua.orbitlab.mobile.ui.screens

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import ua.orbitlab.mobile.qr.QrBitmap
import ua.orbitlab.mobile.ui.OrbitViewModel
import ua.orbitlab.mobile.ui.components.ErrorBanner
import ua.orbitlab.mobile.ui.components.InfoRow
import ua.orbitlab.mobile.ui.components.SectionCard

@Composable
fun QrCodeScreen(vm: OrbitViewModel, onBack: () -> Unit) {
    val mockup = vm.selectedMockup
    var bitmap by remember { mutableStateOf<Bitmap?>(null) }
    var source by remember { mutableStateOf("") }
    var note by remember { mutableStateOf<String?>(null) }
    var loading by remember { mutableStateOf(true) }
    var attempt by remember { mutableIntStateOf(0) }

    LaunchedEffect(mockup?.id, attempt) {
        val current = mockup ?: return@LaunchedEffect
        loading = true
        bitmap = null
        note = null
        val base = vm.sessionState.baseUrl
        val token = vm.sessionState.token
        val result = withContext(Dispatchers.IO) {
            runCatching {
                val client = OkHttpClient.Builder()
                    .connectTimeout(5, TimeUnit.SECONDS)
                    .readTimeout(8, TimeUnit.SECONDS)
                    .build()
                val request = Request.Builder()
                    .url(base + "api/mockups/${current.id}/qr.png")
                    .apply { if (!token.isNullOrBlank()) header("Authorization", "Bearer $token") }
                    .build()
                client.newCall(request).execute().use { response ->
                    if (!response.isSuccessful) error("HTTP ${response.code}")
                    val bytes = response.body?.bytes() ?: error("Порожня відповідь")
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size) ?: error("PNG не розкодовано")
                }
            }
        }
        result.fold(
            onSuccess = {
                bitmap = it
                source = "з сервера"
            },
            onFailure = { error ->
                bitmap = QrBitmap.generate(QrBitmap.payload(current.id, current.serialNumber))
                source = "локально з serial_number"
                note = "Серверний QR недоступний (${error.message}). Код згенеровано в застосунку з серійного номера."
            },
        )
        loading = false
    }

    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("QR-код макета", style = MaterialTheme.typography.titleLarge)
        Spacer(Modifier.height(6.dp))
        Text(
            "Використовується для швидкого вибору макета в застосунку та на стенді.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(16.dp))

        SectionCard {
            Column(
                Modifier.fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                if (loading) {
                    CircularProgressIndicator(Modifier.size(32.dp), strokeWidth = 2.dp)
                    Spacer(Modifier.height(10.dp))
                    Text("Отримання QR...", style = MaterialTheme.typography.bodySmall)
                } else {
                    val image = bitmap
                    if (image != null) {
                        Image(
                            bitmap = image.asImageBitmap(),
                            contentDescription = "QR-код макета ${mockup?.serialNumber}",
                            modifier = Modifier
                                .size(260.dp)
                                .background(Color.White, RoundedCornerShape(8.dp))
                                .padding(8.dp),
                            contentScale = ContentScale.Fit,
                        )
                    } else {
                        ErrorBanner("Не вдалося ні отримати, ні згенерувати QR.")
                    }
                }
                Spacer(Modifier.height(12.dp))
                InfoRow("Джерело", source.ifBlank { "-" })
                InfoRow("Серійний номер", mockup?.serialNumber ?: "-")
                InfoRow("ID макета", mockup?.id?.toString() ?: "-")
                Spacer(Modifier.height(8.dp))
                Button(onClick = { attempt++ }, modifier = Modifier.fillMaxWidth()) {
                    Text("Оновити QR")
                }
            }
        }

        note?.let {
            Spacer(Modifier.height(12.dp))
            Text(
                it,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        Spacer(Modifier.height(16.dp))
        TextButton(onClick = onBack) { Text("Повернутися до макета") }
    }
}
