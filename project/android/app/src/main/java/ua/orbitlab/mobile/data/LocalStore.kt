package ua.orbitlab.mobile.data

import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

@Serializable
data class PendingMeasurement(
    val currentA: Double,
    val temperatureC: Double,
    val ledLoadW: Double,
    val measuredAt: String,
    val source: String = "android-ble",
)

/**
 * Локальна чернетка серії: те, чого немає в контракті бекенду.
 * - виміри, які ще не відправлені (локальна пауза);
 * - нотатка серії, зокрема факт фото стану;
 * - список файлів фото в приватному сховищі застосунку.
 */
@Serializable
data class SeriesDraft(
    val experimentId: Int,
    val note: String = "",
    val paused: Boolean = false,
    val pending: List<PendingMeasurement> = emptyList(),
    val photos: List<String> = emptyList(),
    val updatedAt: Long = 0L,
)

class LocalStore(private val context: android.content.Context) {

    private val json = Json { ignoreUnknownKeys = true; prettyPrint = true }
    private val mutex = Mutex()
    private val draftsFile = File(context.filesDir, "series_drafts.json")
    private val photosDir = File(context.filesDir, "photos").apply { mkdirs() }

    suspend fun draft(experimentId: Int): SeriesDraft = mutex.withLock {
        readAll()[experimentId.toString()] ?: SeriesDraft(experimentId)
    }

    suspend fun save(draft: SeriesDraft) = mutex.withLock {
        val all = readAll().toMutableMap()
        all[draft.experimentId.toString()] = draft.copy(updatedAt = System.currentTimeMillis())
        writeAll(all)
    }

    suspend fun addPending(experimentId: Int, item: PendingMeasurement): SeriesDraft = mutex.withLock {
        val all = readAll().toMutableMap()
        val current = all[experimentId.toString()] ?: SeriesDraft(experimentId)
        val updated = current.copy(
            pending = current.pending + item,
            updatedAt = System.currentTimeMillis(),
        )
        all[experimentId.toString()] = updated
        writeAll(all)
        updated
    }

    suspend fun takePending(experimentId: Int): List<PendingMeasurement> = mutex.withLock {
        val all = readAll().toMutableMap()
        val current = all[experimentId.toString()] ?: return@withLock emptyList()
        all[experimentId.toString()] = current.copy(pending = emptyList(), updatedAt = System.currentTimeMillis())
        writeAll(all)
        current.pending
    }

    suspend fun returnPending(experimentId: Int, items: List<PendingMeasurement>) = mutex.withLock {
        if (items.isEmpty()) return@withLock
        val all = readAll().toMutableMap()
        val current = all[experimentId.toString()] ?: SeriesDraft(experimentId)
        val existing = current.pending.toMutableList()
        items.forEach { existing.add(0, it) }
        all[experimentId.toString()] = current.copy(pending = existing, updatedAt = System.currentTimeMillis())
        writeAll(all)
    }

    suspend fun updateNote(experimentId: Int, note: String): SeriesDraft = mutex.withLock {
        val all = readAll().toMutableMap()
        val current = all[experimentId.toString()] ?: SeriesDraft(experimentId)
        val updated = current.copy(note = note, updatedAt = System.currentTimeMillis())
        all[experimentId.toString()] = updated
        writeAll(all)
        updated
    }

    suspend fun setPaused(experimentId: Int, paused: Boolean): SeriesDraft = mutex.withLock {
        val all = readAll().toMutableMap()
        val current = all[experimentId.toString()] ?: SeriesDraft(experimentId)
        val updated = current.copy(paused = paused, updatedAt = System.currentTimeMillis())
        all[experimentId.toString()] = updated
        writeAll(all)
        updated
    }

    suspend fun newPhotoFile(experimentId: Int): File = withContext(Dispatchers.IO) {
        val stamp = SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())
        File(photosDir, "exp${experimentId}_$stamp.jpg")
    }

    suspend fun attachPhoto(experimentId: Int, file: File): SeriesDraft = mutex.withLock {
        val all = readAll().toMutableMap()
        val current = all[experimentId.toString()] ?: SeriesDraft(experimentId)
        val photoNote = "Фото стану макета: ${file.name}"
        val note = if (current.note.isBlank()) photoNote else "${current.note}\n$photoNote"
        val updated = current.copy(
            photos = current.photos + file.absolutePath,
            note = note,
            updatedAt = System.currentTimeMillis(),
        )
        all[experimentId.toString()] = updated
        writeAll(all)
        updated
    }

    fun photoExists(path: String): Boolean = File(path).exists()

    private fun readAll(): Map<String, SeriesDraft> {
        if (!draftsFile.exists()) return emptyMap()
        return try {
            json.decodeFromString<Map<String, SeriesDraft>>(draftsFile.readText())
        } catch (_: Exception) {
            emptyMap()
        }
    }

    private fun writeAll(all: Map<String, SeriesDraft>) {
        draftsFile.writeText(json.encodeToString(all))
    }
}
