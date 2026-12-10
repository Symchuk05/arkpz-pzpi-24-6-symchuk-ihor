package ua.orbitlab.mobile.data.net

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class TokenDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("token_type") val tokenType: String = "bearer",
)

@Serializable
data class MockupDto(
    val id: Int,
    val name: String,
    @SerialName("serial_number") val serialNumber: String,
    @SerialName("board_revision") val boardRevision: String = "",
    val location: String = "",
    @SerialName("is_active") val isActive: Boolean = true,
)

@Serializable
data class ChannelDto(
    val id: Int,
    @SerialName("mockup_id") val mockupId: Int,
    val code: String,
    val kind: String,
    val unit: String,
    @SerialName("source_label") val sourceLabel: String = "",
    val status: String = "",
    @SerialName("last_seen_at") val lastSeenAt: String? = null,
)

@Serializable
data class ProfileDto(
    val id: Int,
    val name: String,
    @SerialName("source_kind") val sourceKind: String,
    val description: String = "",
    @SerialName("peak_power_w") val peakPowerW: Double = 0.0,
)

@Serializable
data class ExperimentDto(
    val id: Int,
    @SerialName("mockup_id") val mockupId: Int,
    @SerialName("profile_id") val profileId: Int,
    val title: String,
    val status: String,
    @SerialName("limit_current_a") val limitCurrentA: Double,
    @SerialName("limit_temp_c") val limitTempC: Double,
    @SerialName("limit_deficit_pct") val limitDeficitPct: Double,
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("finished_at") val finishedAt: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
)

@Serializable
data class ExperimentCreate(
    @SerialName("mockup_id") val mockupId: Int,
    @SerialName("profile_id") val profileId: Int,
    val title: String,
    @SerialName("limit_current_a") val limitCurrentA: Double = 0.6,
    @SerialName("limit_temp_c") val limitTempC: Double = 55.0,
    @SerialName("limit_deficit_pct") val limitDeficitPct: Double = 35.0,
)

@Serializable
data class MeasurementIn(
    @SerialName("current_a") val currentA: Double,
    @SerialName("temperature_c") val temperatureC: Double,
    @SerialName("led_load_w") val ledLoadW: Double,
    @SerialName("measured_at") val measuredAt: String? = null,
    @SerialName("is_synthetic") val isSynthetic: Boolean = true,
    @SerialName("quality_flag") val qualityFlag: String = "ok",
    val source: String = "android",
)

@Serializable
data class MeasurementBatch(
    val items: List<MeasurementIn>,
)

@Serializable
data class MeasurementDto(
    val id: Int,
    @SerialName("experiment_id") val experimentId: Int,
    @SerialName("measured_at") val measuredAt: String,
    @SerialName("current_a") val currentA: Double,
    @SerialName("temperature_c") val temperatureC: Double,
    @SerialName("led_load_w") val ledLoadW: Double,
    @SerialName("is_synthetic") val isSynthetic: Boolean = false,
    @SerialName("quality_flag") val qualityFlag: String = "ok",
    val source: String = "",
)

@Serializable
data class BalancePointDto(
    val period: String,
    @SerialName("generation_w") val generationW: Double,
    @SerialName("consumption_w") val consumptionW: Double,
    @SerialName("deficit_pct") val deficitPct: Double,
    val samples: Int = 0,
)

@Serializable
data class BalanceReportDto(
    @SerialName("experiment_id") val experimentId: Int,
    @SerialName("profile_id") val profileId: Int,
    val period: String,
    @SerialName("generation_wh") val generationWh: Double,
    @SerialName("consumption_wh") val consumptionWh: Double,
    @SerialName("deficit_pct") val deficitPct: Double,
    @SerialName("max_deficit_pct") val maxDeficitPct: Double = 0.0,
    val points: List<BalancePointDto> = emptyList(),
)

@Serializable
data class LimitsDto(
    @SerialName("current_a") val currentA: Double,
    @SerialName("temp_c") val tempC: Double,
    @SerialName("deficit_pct") val deficitPct: Double,
)

@Serializable
data class SummaryDto(
    @SerialName("experiment_id") val experimentId: Int,
    val title: String = "",
    val status: String = "",
    val samples: Int = 0,
    @SerialName("avg_current_a") val avgCurrentA: Double = 0.0,
    @SerialName("max_temp_c") val maxTempC: Double = 0.0,
    @SerialName("avg_led_w") val avgLedW: Double = 0.0,
    @SerialName("energy_wh") val energyWh: Double = 0.0,
    @SerialName("voltage_v") val voltageV: Double = 0.0,
    @SerialName("generation_wh") val generationWh: Double = 0.0,
    @SerialName("deficit_pct") val deficitPct: Double = 0.0,
    val limits: LimitsDto? = null,
)

@Serializable
data class AlertDto(
    val id: Int,
    @SerialName("mockup_id") val mockupId: Int,
    @SerialName("experiment_id") val experimentId: Int? = null,
    @SerialName("rule_type") val ruleType: String,
    val severity: String,
    val message: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("resolved_at") val resolvedAt: String? = null,
)

@Serializable
data class UserDto(
    val id: Int,
    val email: String,
    @SerialName("full_name") val fullName: String = "",
    val role: String = "operator",
)

@Serializable
data class ExplainRequest(
    @SerialName("experiment_id") val experimentId: Int,
)

@Serializable
data class ExplainOutDto(
    @SerialName("experiment_id") val experimentId: Int,
    @SerialName("deficit_pct") val deficitPct: Double,
    val provider: String,
    val summary: String,
    val factors: List<String> = emptyList(),
)
