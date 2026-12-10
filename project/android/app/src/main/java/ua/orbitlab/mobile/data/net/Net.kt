package ua.orbitlab.mobile.data.net

import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.ResponseBody
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import okhttp3.MediaType.Companion.toMediaType
import java.util.concurrent.TimeUnit

/**
 * Помилка звернення до API з текстом, який можна показати людині.
 * code = 0 означає мережеву проблему без HTTP-відповіді.
 */
class ApiException(
    val code: Int,
    message: String,
    val detail: String? = null,
) : Exception(message)

object Net {

    val json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        coerceInputValues = true
    }

    fun normalizeBaseUrl(raw: String): String {
        var value = raw.trim()
        if (value.isEmpty()) value = "http://10.0.2.2:8000/"
        if (!value.startsWith("http://") && !value.startsWith("https://")) {
            value = "http://$value"
        }
        if (!value.endsWith("/")) value = "$value/"
        return value
    }

    fun create(baseUrl: String, tokenProvider: () -> String?): ApiService {
        val logger = HttpLoggingInterceptor().apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }
        val client = OkHttpClient.Builder()
            .connectTimeout(8, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .addInterceptor { chain ->
                val builder = chain.request().newBuilder()
                    .header("Accept", "application/json")
                tokenProvider()?.let { builder.header("Authorization", "Bearer $it") }
                chain.proceed(builder.build())
            }
            .addInterceptor(logger)
            .build()

        return Retrofit.Builder()
            .baseUrl(normalizeBaseUrl(baseUrl))
            .client(client)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(ApiService::class.java)
    }

    fun mapThrowable(error: Throwable): ApiException {
        if (error is ApiException) return error
        if (error is HttpException) {
            val code = error.code()
            val body = error.response()?.errorBody()?.string()
            val detail = extractDetail(body)
            val message = when (code) {
                401 -> "Сесія завершилася або пароль невірний. Увійдіть знову."
                403 -> "Недостатньо прав доступу для цієї дії."
                404 -> detail ?: "Запис не знайдено на сервері."
                409 -> detail ?: "Стан на сервері вже змінився. Оновіть дані."
                422 -> detail ?: "Перевірте дані: сервер відхилив запит."
                in 500..599 -> "Сервер тимчасово недоступний. Спробуйте пізніше."
                else -> detail ?: "Сервер повернув помилку $code."
            }
            return ApiException(code, message, detail)
        }
        return when (error) {
            is UnknownHostException -> ApiException(0, "Не вдалося знайти сервер. Перевірте адресу API в налаштуваннях.")
            is SocketTimeoutException -> ApiException(0, "Сервер не відповідає вчасно. Перевірте мережу.")
            is IOException -> ApiException(0, "Немає зв'язку з сервером. Перевірте мережу та адресу API.")
            else -> ApiException(0, "Неочікувана помилка: ${error.message ?: error::class.simpleName}")
        }
    }

    private fun extractDetail(body: String?): String? {
        if (body.isNullOrBlank()) return null
        return try {
            val obj = json.parseToJsonElement(body).jsonObject
            when (val detail = obj["detail"]) {
                null -> null
                is kotlinx.serialization.json.JsonArray -> detail.joinToString("; ") { item ->
                    val entry = item.jsonObject
                    val loc = entry["loc"]?.jsonArray
                        ?.mapNotNull { (it as? kotlinx.serialization.json.JsonPrimitive)?.contentOrNull }
                        ?.drop(1)
                        ?.joinToString(".")
                        .orEmpty()
                    val text = entry["msg"]?.jsonPrimitive?.contentOrNull ?: "некоректне значення"
                    if (loc.isEmpty()) text else "$loc: $text"
                }
                is kotlinx.serialization.json.JsonPrimitive -> detail.contentOrNull
                else -> null
            }
        } catch (_: Exception) {
            body.take(300)
        }
    }

    fun isUnauthorized(error: Throwable): Boolean =
        (error as? ApiException)?.code == 401 || (error as? HttpException)?.code() == 401

    @Suppress("unused")
    fun emptyBody(): ResponseBody? = null
}
