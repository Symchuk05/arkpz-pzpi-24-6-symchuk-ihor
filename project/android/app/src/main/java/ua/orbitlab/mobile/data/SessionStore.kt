package ua.orbitlab.mobile.data

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore: DataStore<Preferences> by preferencesDataStore(name = "orbitlab_session")

data class SessionState(
    val baseUrl: String,
    val token: String?,
    val email: String,
    val displayName: String,
    val theme: String,
) {
    val isLoggedIn: Boolean get() = !token.isNullOrBlank()
}

/**
 * Зберігає адресу API, токен і налаштування теми.
 * Токен і адреса дублюються в полях для синхронного доступу з інтерсептора OkHttp.
 */
class SessionStore(private val context: Context) {

    @Volatile var cachedToken: String? = null
        private set
    @Volatile var cachedBaseUrl: String = DEFAULT_BASE_URL
        private set

    val state: Flow<SessionState> = context.dataStore.data.map { prefs ->
        val baseUrl = prefs[KEY_BASE_URL] ?: DEFAULT_BASE_URL
        val token = prefs[KEY_TOKEN]
        val email = prefs[KEY_EMAIL].orEmpty()
        val name = prefs[KEY_NAME].orEmpty()
        val theme = prefs[KEY_THEME] ?: THEME_SYSTEM
        cachedToken = token
        cachedBaseUrl = baseUrl
        SessionState(baseUrl, token, email, name, theme)
    }

    suspend fun saveBaseUrl(value: String) {
        val normalized = normalize(value)
        cachedBaseUrl = normalized
        context.dataStore.edit { it[KEY_BASE_URL] = normalized }
    }

    suspend fun saveSession(token: String, email: String, displayName: String) {
        cachedToken = token
        context.dataStore.edit {
            it[KEY_TOKEN] = token
            it[KEY_EMAIL] = email
            it[KEY_NAME] = displayName
        }
    }

    suspend fun saveTheme(value: String) {
        context.dataStore.edit { it[KEY_THEME] = value }
    }

    suspend fun clearSession() {
        cachedToken = null
        context.dataStore.edit {
            it.remove(KEY_TOKEN)
            it.remove(KEY_EMAIL)
            it.remove(KEY_NAME)
        }
    }

    companion object {
        const val DEFAULT_BASE_URL = "http://10.0.2.2:8000/"
        const val THEME_SYSTEM = "system"
        const val THEME_LIGHT = "light"
        const val THEME_DARK = "dark"

        private val KEY_BASE_URL = stringPreferencesKey("base_url")
        private val KEY_TOKEN = stringPreferencesKey("token")
        private val KEY_EMAIL = stringPreferencesKey("email")
        private val KEY_NAME = stringPreferencesKey("display_name")
        private val KEY_THEME = stringPreferencesKey("theme")

        fun normalize(raw: String): String {
            var value = raw.trim()
            if (value.isEmpty()) return DEFAULT_BASE_URL
            if (!value.startsWith("http://") && !value.startsWith("https://")) {
                value = "http://$value"
            }
            if (!value.endsWith("/")) value = "$value/"
            return value
        }
    }
}
