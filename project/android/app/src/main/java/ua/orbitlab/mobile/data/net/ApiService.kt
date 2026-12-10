package ua.orbitlab.mobile.data.net

import retrofit2.http.Body
import retrofit2.http.Field
import retrofit2.http.FormUrlEncoded
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query

interface ApiService {

    @FormUrlEncoded
    @POST("api/auth/token")
    suspend fun token(
        @Field("username") username: String,
        @Field("password") password: String,
    ): TokenDto

    @GET("api/auth/me")
    suspend fun me(): UserDto

    @GET("api/mockups")
    suspend fun mockups(): List<MockupDto>

    @GET("api/mockups/{id}/channels")
    suspend fun channels(@Path("id") mockupId: Int): List<ChannelDto>

    @GET("api/profiles")
    suspend fun profiles(): List<ProfileDto>

    @GET("api/experiments")
    suspend fun experiments(@Query("mockup_id") mockupId: Int? = null): List<ExperimentDto>

    @POST("api/experiments")
    suspend fun createExperiment(@Body body: ExperimentCreate): ExperimentDto

    @GET("api/experiments/{id}")
    suspend fun experiment(@Path("id") id: Int): ExperimentDto

    @POST("api/experiments/{id}/start")
    suspend fun start(@Path("id") id: Int): ExperimentDto

    @POST("api/experiments/{id}/finish")
    suspend fun finish(@Path("id") id: Int): ExperimentDto

    @POST("api/experiments/{id}/measurements")
    suspend fun addMeasurement(
        @Path("id") id: Int,
        @Body body: MeasurementIn,
    ): MeasurementDto

    @POST("api/experiments/{id}/measurements/batch")
    suspend fun addBatch(
        @Path("id") id: Int,
        @Body body: MeasurementBatch,
    ): List<MeasurementDto>

    @GET("api/analytics/balance")
    suspend fun balance(
        @Query("experiment_id") experimentId: Int,
        @Query("period") period: String = "5min",
    ): BalanceReportDto

    @GET("api/analytics/summary")
    suspend fun summary(@Query("experiment_id") experimentId: Int): SummaryDto

    @GET("api/alerts")
    suspend fun alerts(): List<AlertDto>

    @POST("api/alerts/{id}/resolve")
    suspend fun resolveAlert(@Path("id") id: Int): AlertDto

    @POST("api/analytics/explain")
    suspend fun explain(@Body body: ExplainRequest): ExplainOutDto
}
