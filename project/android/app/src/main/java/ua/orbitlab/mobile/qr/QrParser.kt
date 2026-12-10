package ua.orbitlab.mobile.qr

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/**
 * Вміст QR-коду макета.
 *
 * Основний формат - той, що віддає бекенд у GET /api/mockups/{id}/qr.png:
 * {"mockup_id":1,"serial_number":"ORB-MK-2026-0148"}.
 * Запасний шлях - QR лише з серійним номером (якщо QR-ендпоінт недоступний,
 * застосунок генерує такий код локально і шукає макет за serial_number).
 */
@Serializable
data class QrPayload(
    val mockup_id: Int = 0,
    val serial_number: String = "",
)

object QrParser {

    private val json = Json { ignoreUnknownKeys = true }

    fun parse(raw: String): QrPayload? {
        val text = raw.trim()
        if (text.isEmpty()) return null
        if (text.startsWith("{")) {
            return try {
                val payload = json.decodeFromString<QrPayload>(text)
                if (payload.mockup_id > 0 || payload.serial_number.isNotBlank()) payload else null
            } catch (_: Exception) {
                null
            }
        }
        if (text.length >= 3) return QrPayload(mockup_id = 0, serial_number = text)
        return null
    }
}
