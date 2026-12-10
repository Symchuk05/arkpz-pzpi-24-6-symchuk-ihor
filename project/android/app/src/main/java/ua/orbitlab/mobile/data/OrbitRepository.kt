package ua.orbitlab.mobile.data

import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import ua.orbitlab.mobile.data.net.ApiException
import ua.orbitlab.mobile.data.net.ApiService
import ua.orbitlab.mobile.data.net.BalanceReportDto
import ua.orbitlab.mobile.data.net.ChannelDto
import ua.orbitlab.mobile.data.net.ExperimentCreate
import ua.orbitlab.mobile.data.net.ExperimentDto
import ua.orbitlab.mobile.data.net.ExplainOutDto
import ua.orbitlab.mobile.data.net.ExplainRequest
import ua.orbitlab.mobile.data.net.MeasurementBatch
import ua.orbitlab.mobile.data.net.MeasurementDto
import ua.orbitlab.mobile.data.net.MeasurementIn
import ua.orbitlab.mobile.data.net.MockupDto
import ua.orbitlab.mobile.data.net.Net
import ua.orbitlab.mobile.data.net.ProfileDto
import ua.orbitlab.mobile.data.net.SummaryDto
import ua.orbitlab.mobile.data.net.UserDto

class OrbitRepository(
    private val session: SessionStore,
    val local: LocalStore,
) {

    @Volatile private var service: ApiService? = null
    @Volatile private var serviceBaseUrl: String = ""

    private fun api(): ApiService {
        val base = session.cachedBaseUrl
        val existing = service
        if (existing != null && serviceBaseUrl == base) return existing
        return synchronized(this) {
            val again = service
            if (again != null && serviceBaseUrl == base) {
                again
            } else {
                val created = Net.create(base) { session.cachedToken }
                service = created
                serviceBaseUrl = base
                created
            }
        }
    }

    private suspend fun <T> call(block: suspend ApiService.() -> T): T = withContext(Dispatchers.IO) {
        try {
            api().block()
        } catch (error: Exception) {
            throw Net.mapThrowable(error)
        }
    }

    suspend fun login(email: String, password: String): UserDto {
        val token = call { token(email.trim(), password) }
        session.saveSession(token.accessToken, email.trim(), "")
        return try {
            val me = call { me() }
            session.saveSession(token.accessToken, me.email, me.fullName)
            me
        } catch (_: ApiException) {
            UserDto(id = 0, email = email.trim(), fullName = "", role = "operator")
        }
    }

    suspend fun me(): UserDto = call { me() }

    suspend fun mockups(): List<MockupDto> = call { mockups() }

    suspend fun channels(mockupId: Int): List<ChannelDto> = call { channels(mockupId) }

    suspend fun profiles(): List<ProfileDto> = call { profiles() }

    suspend fun experiments(mockupId: Int? = null): List<ExperimentDto> = call { experiments(mockupId) }

    suspend fun experiment(id: Int): ExperimentDto = call { experiment(id) }

    suspend fun createExperiment(
        mockupId: Int,
        profileId: Int,
        title: String,
        limitCurrentA: Double,
        limitTempC: Double,
        limitDeficitPct: Double,
    ): ExperimentDto = call {
        createExperiment(
            ExperimentCreate(
                mockupId = mockupId,
                profileId = profileId,
                title = title,
                limitCurrentA = limitCurrentA,
                limitTempC = limitTempC,
                limitDeficitPct = limitDeficitPct,
            ),
        )
    }

    suspend fun start(id: Int): ExperimentDto = call { start(id) }

    suspend fun finish(id: Int): ExperimentDto = call { finish(id) }

    suspend fun balance(experimentId: Int, period: String): BalanceReportDto =
        call { balance(experimentId, period) }

    suspend fun summary(experimentId: Int): SummaryDto = call { summary(experimentId) }

    suspend fun alerts() = call { alerts() }

    suspend fun resolveAlert(id: Int) = call { resolveAlert(id) }

    suspend fun explain(experimentId: Int): ExplainOutDto = call { explain(ExplainRequest(experimentId)) }

    suspend fun addMeasurement(experimentId: Int, item: MeasurementIn): MeasurementDto =
        call { addMeasurement(experimentId, item) }

    suspend fun sendBatch(experimentId: Int, items: List<MeasurementIn>): List<MeasurementDto> =
        call { addBatch(experimentId, MeasurementBatch(items)) }

    suspend fun flushPending(experimentId: Int): Int {
        val pending = local.takePending(experimentId)
        if (pending.isEmpty()) return 0
        return try {
            val payload = pending.map {
                MeasurementIn(
                    currentA = it.currentA,
                    temperatureC = it.temperatureC,
                    ledLoadW = it.ledLoadW,
                    measuredAt = it.measuredAt,
                    isSynthetic = true,
                    qualityFlag = "ok",
                    source = it.source,
                )
            }
            sendBatch(experimentId, payload).size
        } catch (error: Exception) {
            local.returnPending(experimentId, pending)
            throw error
        }
    }

    suspend fun logout() = session.clearSession()

    fun photoFile(path: String): File = File(path)
}
