package id.bgap.pos.data

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import java.util.UUID

/** Server URL and API token are encrypted at rest with Android Keystore-backed AES keys. */
class SecureSettingsStore(context: Context) {
    private val prefs = EncryptedSharedPreferences.create(
        context,
        "bgap_secure_settings",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    fun serverUrl(): String = prefs.getString(KEY_SERVER, DEFAULT_SERVER) ?: DEFAULT_SERVER
    fun token(): String = prefs.getString(KEY_TOKEN, "") ?: ""
    fun deviceId(): String {
        val existing = prefs.getString(KEY_DEVICE, null)
        if (!existing.isNullOrBlank()) return existing
        return UUID.randomUUID().toString().also { prefs.edit().putString(KEY_DEVICE, it).apply() }
    }
    fun save(serverUrl: String, token: String) {
        prefs.edit().putString(KEY_SERVER, serverUrl.trim().let { if (it.endsWith("/")) it else "$it/" })
            .putString(KEY_TOKEN, token.trim()).apply()
    }

    companion object {
        const val DEFAULT_SERVER = "https://10.0.2.2:8765/"
        private const val KEY_SERVER = "server_url"
        private const val KEY_TOKEN = "api_token"
        private const val KEY_DEVICE = "device_id"
    }
}
