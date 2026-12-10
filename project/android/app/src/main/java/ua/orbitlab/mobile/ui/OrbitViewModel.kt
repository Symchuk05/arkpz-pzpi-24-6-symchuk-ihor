package ua.orbitlab.mobile.ui

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import kotlin.math.sin
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import ua.orbitlab.mobile.OrbitLabApp
import ua.orbitlab.mobile.data.PendingMeasurement
import ua.orbitlab.mobile.data.SeriesDraft
import ua.orbitlab.mobile.data.SessionState
import ua.orbitlab.mobile.data.net.ApiException
import ua.orbitlab.mobile.data.net.BalanceReportDto
import ua.orbitlab.mobile.data.net.ChannelDto
import ua.orbitlab.mobile.data.net.ExperimentDto
import ua.orbitlab.mobile.data.net.ExplainOutDto
import ua.orbitlab.mobile.data.net.MeasurementIn
import ua.orbitlab.mobile.data.net.MockupDto
import ua.orbitlab.mobile.data.net.ProfileDto
import ua.orbitlab.mobile.data.net.SummaryDto
import ua.orbitlab.mobile.data.net.UserDto
import ua.orbitlab.mobile.qr.QrPayload
import ua.orbitlab.mobile.qr.QrParser
import ua.orbitlab.mobile.ble.Esp32BleClient

data class UiMessage(val text: String, val isError: Boolean = false)

class OrbitViewModel(application: Application) : AndroidViewModel(application) {

    private val container = (application as OrbitLabApp).container
    private val repo = container.repository
    private val session = container.sessionStore
    val local = container.localStore
    val ble: Esp32BleClient = container.bleClient

    var sessionState by mutableStateOf(SessionState(session.cachedBaseUrl, null, "", "", "system"))
        private set

    var user by mutableStateOf<UserDto?>(null)
        private set

    // Вхід
    var email by mutableStateOf("")
    var password by mutableStateOf("")
    var baseUrlInput by mutableStateOf(session.cachedBaseUrl)
    var isLoggingIn by mutableStateOf(false)
        private set
    var loginError by mutableStateOf<String?>(null)

    // Макети
    var mockups by mutableStateOf<List<MockupDto>>(emptyList())
        private set
    var isLoadingMockups by mutableStateOf(false)
        private set
    var mockupsError by mutableStateOf<String?>(null)

    // Деталі макета
    var selectedMockup by mutableStateOf<MockupDto?>(null)
        private set
    var channels by mutableStateOf<List<ChannelDto>>(emptyList())
        private set
    var profiles by mutableStateOf<List<ProfileDto>>(emptyList())
        private set
    var experiments by mutableStateOf<List<ExperimentDto>>(emptyList())
        private set
    var isLoadingMockup by mutableStateOf(false)
        private set
    var mockupError by mutableStateOf<String?>(null)

    // Серія
    var experiment by mutableStateOf<ExperimentDto?>(null)
        private set
    var balance by mutableStateOf<BalanceReportDto?>(null)
        private set
    var summary by mutableStateOf<SummaryDto?>(null)
        private set
    var draft by mutableStateOf<SeriesDraft?>(null)
        private set
    var noteText by mutableStateOf("")
    var seriesError by mutableStateOf<String?>(null)
    var isSeriesBusy by mutableStateOf(false)
        private set
    var simulatorOn by mutableStateOf(false)
        private set
    var sentCount by mutableStateOf(0)
        private set
    var explanation by mutableStateOf<ExplainOutDto?>(null)
        private set
    var isExplaining by mutableStateOf(false)
        private set
    var message by mutableStateOf<UiMessage?>(null)

    var sessionLoaded by mutableStateOf(false)
        private set

    var navigateTo by mutableStateOf<String?>(null)
        private set

    private var pollingJob: Job? = null
    private var simulatorJob: Job? = null
    private var sampleBuffer = mutableListOf<MeasurementIn>()

    init {
        viewModelScope.launch {
            session.state.collectLatest { state ->
                sessionState = state
                baseUrlInput = state.baseUrl
                sessionLoaded = true
                if (state.token.isNullOrBlank()) {
                    user = null
                }
            }
        }
    }

    fun consumeNavigation() {
        navigateTo = null
    }

    fun navigate(route: String) {
        navigateTo = route
    }

    fun clearMessage() {
        message = null
    }

    // ---------- Вхід ----------

    fun login() {
        if (isLoggingIn) return
        if (email.isBlank() || password.isBlank()) {
            loginError = "Введіть електронну пошту і пароль."
            return
        }
        isLoggingIn = true
        loginError = null
        viewModelScope.launch {
            try {
                val account = repo.login(email, password)
                user = account
                password = ""
                navigateTo = "mockups"
                loadMockups()
            } catch (error: Exception) {
                loginError = (error as? ApiException)?.message ?: "Не вдалося увійти."
            } finally {
                isLoggingIn = false
            }
        }
    }

    fun loginWithCurrentSettings() {
        viewModelScope.launch {
            saveBaseUrl(baseUrlInput)
            login()
        }
    }

    suspend fun saveBaseUrl(raw: String) {
        val normalized = ua.orbitlab.mobile.data.SessionStore.normalize(raw)
        session.saveBaseUrl(normalized)
        baseUrlInput = normalized
    }

    fun saveBaseUrlAndReload(raw: String) {
        viewModelScope.launch {
            saveBaseUrl(raw)
            try {
                user = repo.me()
                loadMockups()
                message = UiMessage("Адресу API збережено: $baseUrlInput")
            } catch (error: Exception) {
                handle(error) { message = UiMessage(it, isError = true) }
            }
        }
    }

    fun logout() {
        stopSimulator()
        stopPolling()
        viewModelScope.launch {
            repo.logout()
            mockups = emptyList()
            experiments = emptyList()
            selectedMockup = null
            experiment = null
            navigateTo = "login"
        }
    }

    // ---------- Тема ----------

    fun setTheme(value: String) {
        viewModelScope.launch { session.saveTheme(value) }
    }

    // ---------- Макети ----------

    fun loadMockups() {
        if (isLoadingMockups) return
        isLoadingMockups = true
        mockupsError = null
        viewModelScope.launch {
            try {
                mockups = repo.mockups()
            } catch (error: Exception) {
                handle(error) { mockupsError = it }
            } finally {
                isLoadingMockups = false
            }
        }
    }

    fun openMockup(mockup: MockupDto) {
        selectedMockup = mockup
        channels = emptyList()
        experiments = emptyList()
        isLoadingMockup = true
        mockupError = null
        viewModelScope.launch {
            try {
                channels = repo.channels(mockup.id)
                profiles = repo.profiles()
                experiments = repo.experiments(mockup.id)
            } catch (error: Exception) {
                handle(error) { mockupError = it }
            } finally {
                isLoadingMockup = false
            }
        }
    }

    fun findMockup(payload: QrPayload): MockupDto? =
        mockups.firstOrNull { payload.mockup_id > 0 && it.id == payload.mockup_id }
            ?: mockups.firstOrNull {
                payload.serial_number.isNotBlank() &&
                    it.serialNumber.equals(payload.serial_number, ignoreCase = true)
            }

    fun onQrText(raw: String): QrPayload? {
        val payload = QrParser.parse(raw) ?: return null
        return payload
    }

    // ---------- Серія ----------

    fun createExperiment(
        mockupId: Int,
        profileId: Int,
        title: String,
        limitCurrentA: Double,
        limitTempC: Double,
        limitDeficitPct: Double,
        onCreated: (Int) -> Unit,
    ) {
        if (isSeriesBusy) return
        isSeriesBusy = true
        mockupError = null
        viewModelScope.launch {
            try {
                val created = repo.createExperiment(
                    mockupId, profileId, title, limitCurrentA, limitTempC, limitDeficitPct,
                )
                experiments = repo.experiments(mockupId)
                message = UiMessage("Серію «${created.title}» створено.")
                onCreated(created.id)
            } catch (error: Exception) {
                handle(error) { mockupError = it }
            } finally {
                isSeriesBusy = false
            }
        }
    }

    fun openExperiment(id: Int) {
        stopSimulator()
        experiment = null
        balance = null
        summary = null
        draft = null
        explanation = null
        seriesError = null
        sentCount = 0
        sampleBuffer.clear()
        viewModelScope.launch {
            try {
                val loaded = repo.experiment(id)
                experiment = loaded
                selectedMockup = mockups.firstOrNull { it.id == loaded.mockupId } ?: selectedMockup
                val stored = repo.local.draft(id)
                draft = stored
                noteText = stored.note
                refreshSeries()
            } catch (error: Exception) {
                handle(error) { seriesError = it }
            }
        }
    }

    fun refreshSeries() {
        val current = experiment ?: return
        viewModelScope.launch {
            try {
                experiment = repo.experiment(current.id)
                balance = repo.balance(current.id, "5min")
                summary = repo.summary(current.id)
                draft = repo.local.draft(current.id)
            } catch (error: Exception) {
                handle(error) { seriesError = it }
            }
        }
    }

    fun startPolling() {
        if (pollingJob != null) return
        pollingJob = viewModelScope.launch {
            while (isActive) {
                refreshSeries()
                delay(10_000)
            }
        }
    }

    fun stopPolling() {
        pollingJob?.cancel()
        pollingJob = null
    }

    fun startSeries() {
        val current = experiment ?: return
        runAction {
            experiment = repo.start(current.id)
            message = UiMessage("Серію запущено.")
            refreshSeries()
        }
    }

    fun finishSeries() {
        val current = experiment ?: return
        runAction {
            stopSimulator()
            val pendingBefore = draft?.pending?.size ?: 0
            if (pendingBefore > 0) {
                runCatching { repo.flushPending(current.id) }
            }
            experiment = repo.finish(current.id)
            message = UiMessage("Серію завершено.")
            refreshSeries()
        }
    }

    fun pauseLocally() {
        val current = experiment ?: return
        viewModelScope.launch {
            val buffered = sampleBuffer.toList()
            sampleBuffer.clear()
            for (item in buffered) {
                repo.local.addPending(
                    current.id,
                    PendingMeasurement(
                        currentA = item.currentA,
                        temperatureC = item.temperatureC,
                        ledLoadW = item.ledLoadW,
                        measuredAt = item.measuredAt ?: utcTimestamp(),
                        source = item.source,
                    ),
                )
            }
            draft = repo.local.setPaused(current.id, true)
            message = UiMessage(
                "Локальна пауза: відправлення зупинено, у чернетці ${draft?.pending?.size ?: 0} вимірів.",
            )
        }
    }

    fun resumeFromPause() {
        val current = experiment ?: return
        viewModelScope.launch {
            draft = repo.local.setPaused(current.id, false)
            message = UiMessage("Відправлення відновлено.")
        }
    }

    fun saveNote() {
        val current = experiment ?: return
        viewModelScope.launch {
            draft = repo.local.updateNote(current.id, noteText)
            message = UiMessage("Нотатку серії збережено.")
        }
    }

    fun attachPhoto(path: String) {
        val current = experiment ?: return
        viewModelScope.launch {
            draft = repo.local.attachPhoto(current.id, java.io.File(path))
            noteText = draft?.note.orEmpty()
            message = UiMessage("Фото стану додано до серії.")
        }
    }

    fun startSimulator() {
        val current = experiment ?: return
        if (simulatorOn) return
        simulatorOn = true
        simulatorJob = viewModelScope.launch {
            var tick = 0
            while (isActive) {
                val preview = repo.local.draft(current.id)
                if (preview.paused) {
                    delay(2_000)
                    continue
                }
                val seconds = System.currentTimeMillis() / 1000.0
                val wave = sin((seconds / 40.0) + tick * 0.1)
                val sample = MeasurementIn(
                    currentA = round3(0.34 + 0.05 * wave),
                    temperatureC = round3(26.5 + 1.4 * wave),
                    ledLoadW = round3(1.8 + 0.5 * wave),
                    measuredAt = utcTimestamp(),
                    isSynthetic = true,
                    qualityFlag = "ok",
                    source = "android-demo",
                )
                sampleBuffer.add(sample)
                tick++
                if (sampleBuffer.size >= 3) {
                    sendBuffered(current.id)
                }
                delay(5_000)
            }
        }
    }

    fun stopSimulator() {
        simulatorOn = false
        simulatorJob?.cancel()
        simulatorJob = null
    }

    private suspend fun sendBuffered(experimentId: Int) {
        val batch = sampleBuffer.toList()
        if (batch.isEmpty()) return
        sampleBuffer.clear()
        try {
            if (experiment?.status == "finished") return
            val saved = repo.sendBatch(experimentId, batch)
            sentCount += saved.size
            balance = repo.balance(experimentId, "5min")
            summary = repo.summary(experimentId)
        } catch (error: Exception) {
            batch.forEach { item ->
                repo.local.addPending(
                    experimentId,
                    PendingMeasurement(
                        currentA = item.currentA,
                        temperatureC = item.temperatureC,
                        ledLoadW = item.ledLoadW,
                        measuredAt = item.measuredAt ?: utcTimestamp(),
                        source = item.source,
                    ),
                )
            }
            draft = repo.local.draft(experimentId)
            handle(error) { seriesError = it }
        }
    }

    fun sendPendingNow() {
        val current = experiment ?: return
        viewModelScope.launch {
            try {
                val count = repo.flushPending(current.id)
                draft = repo.local.draft(current.id)
                message = UiMessage(if (count > 0) "Надіслано $count вимірів з чернетки." else "Чернетка порожня.")
                refreshSeries()
            } catch (error: Exception) {
                handle(error) { seriesError = it }
            }
        }
    }

    fun explain() {
        val current = experiment ?: return
        if (isExplaining) return
        isExplaining = true
        viewModelScope.launch {
            try {
                explanation = repo.explain(current.id)
            } catch (error: Exception) {
                handle(error) { seriesError = it }
            } finally {
                isExplaining = false
            }
        }
    }

    // ---------- BLE ----------

    fun startBleScan() {
        ble.startScan()
    }

    fun stopBleScan() {
        ble.stopScan()
    }

    fun connectDevice(address: String) {
        ble.connect(address)
    }

    fun disconnectDevice() {
        ble.disconnect()
    }

    fun sendExperimentToDevice() {
        val current = experiment
        if (current == null) {
            message = UiMessage("Спочатку відкрийте серію.", isError = true)
            return
        }
        val serial = "EXP-${current.id}"
        if (!ble.writeExperimentSerial(serial)) {
            message = UiMessage(ble.status.value.ifBlank { "Запис у макет не виконано." }, isError = true)
        }
    }

    // ---------- Службове ----------

    private fun runAction(block: suspend () -> Unit) {
        if (isSeriesBusy) return
        isSeriesBusy = true
        viewModelScope.launch {
            try {
                block()
            } catch (error: Exception) {
                handle(error) { seriesError = it }
            } finally {
                isSeriesBusy = false
            }
        }
    }

    private fun handle(error: Exception, assign: (String) -> Unit) {
        val api = error as? ApiException
        if (api?.code == 401) {
            viewModelScope.launch {
                repo.logout()
                navigateTo = "login"
            }
            assign("Сесія завершилася. Увійдіть знову.")
            return
        }
        assign(api?.message ?: (error.message ?: "Невідома помилка."))
    }

    private fun round3(value: Double): Double = Math.round(value * 1000.0) / 1000.0

    private fun utcTimestamp(): String {
        val format = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US)
        format.timeZone = TimeZone.getTimeZone("UTC")
        return format.format(Date())
    }
}
