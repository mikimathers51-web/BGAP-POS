package id.bgap.pos

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import id.bgap.pos.data.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.util.UUID

 data class AppUiState(
    val serverUrl: String = SecureSettingsStore.DEFAULT_SERVER,
    val token: String = "",
    val username: String = "",
    val isLoggedIn: Boolean = false,
    val connection: ConnectionState = ConnectionState.UNKNOWN,
    val serverMessage: String = "Belum diperiksa",
    val isBusy: Boolean = false,
    val lastBarcode: String = "",
    val message: String = "",
    val dashboard: Map<String, Any?> = emptyMap(),
    val items: List<Map<String, Any?>> = emptyList(),
    val customers: List<Map<String, Any?>> = emptyList(),
    val suppliers: List<Map<String, Any?>> = emptyList(),
    val cashAccounts: List<Map<String, Any?>> = emptyList(),
    val unit: Map<String, Any?>? = null,
    val queue: List<PendingOperation> = emptyList(),
    val cursor: Long = 0,
    val inboxCount: Int = 0
)

enum class ConnectionState { UNKNOWN, CONNECTED, DISCONNECTED }

class AppViewModel(application: Application) : AndroidViewModel(application) {
    private val store = SecureSettingsStore(application)
    private val localDb = BgapLocalDb.get(application)
    private val _state = MutableStateFlow(AppUiState(serverUrl = store.serverUrl(), token = store.token(), isLoggedIn = false))
    val state: StateFlow<AppUiState> = _state.asStateFlow()

    private fun api(): BgapApi = createApi(ApiConfig().apply { baseUrl = store.serverUrl(); token = store.token(); deviceId = store.deviceId() })

    fun login(username: String, password: String) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Memeriksa akun…")
        try {
            val response = withContext(Dispatchers.IO) {
                val cfg = ApiConfig().apply { baseUrl = store.serverUrl(); deviceId = store.deviceId() }
                createApi(cfg).login(mapOf("username" to username.trim(), "password" to password))
            }
            val token = response["token"]?.toString().orEmpty()
            if (response["ok"] != true || token.isBlank()) throw IllegalStateException(response["error"]?.toString() ?: "Login gagal")
            store.save(store.serverUrl(), token)
            val user = response["user"] as? Map<*, *>
            _state.value = _state.value.copy(token = token, username = user?.get("nama")?.toString() ?: username, isLoggedIn = true, isBusy = false, message = "Login berhasil")
            checkHealth()
            loadDashboardData()
        } catch (e: Exception) {
            _state.value = _state.value.copy(isBusy = false, isLoggedIn = false, message = e.message ?: "Login gagal")
        }
    }

    fun logout() = viewModelScope.launch {
        try { withContext(Dispatchers.IO) { api().logout() } } catch (_: Exception) { }
        store.save(store.serverUrl(), "")
        _state.value = _state.value.copy(token = "", username = "", isLoggedIn = false, message = "Anda telah keluar")
    }

    fun saveSettingsAndCheck(serverUrl: String, token: String) {
        val normalized = serverUrl.trim().let { if (it.endsWith("/")) it else "$it/" }
        if (!normalized.startsWith("https://")) {
            _state.value = _state.value.copy(serverMessage = "Untuk keamanan, server wajib menggunakan HTTPS.", connection = ConnectionState.DISCONNECTED)
            return
        }
        store.save(normalized, token)
        _state.value = _state.value.copy(serverUrl = normalized, token = token, serverMessage = "Pengaturan tersimpan. Memeriksa server…")
        checkHealth()
    }

    fun checkHealth() = viewModelScope.launch {
        val currentUrl = store.serverUrl()
        _state.value = _state.value.copy(isBusy = true, serverMessage = "Memeriksa koneksi…")
        try {
            val response = withContext(Dispatchers.IO) { api().health() }
            val ok = response["ok"] == true
            _state.value = _state.value.copy(connection = if (ok) ConnectionState.CONNECTED else ConnectionState.DISCONNECTED,
                serverMessage = if (ok) "Terhubung • ${response["service"] ?: "BGAP POS API"} (API ${response["api_version"] ?: "?"})" else "Respons server tidak valid", isBusy = false, serverUrl = currentUrl)
        } catch (e: Exception) { _state.value = _state.value.copy(connection = ConnectionState.DISCONNECTED, serverMessage = e.message?.take(160) ?: "Tidak dapat menghubungi server", isBusy = false) }
    }

    fun loadDashboardData() = viewModelScope.launch {
        try {
            val response = withContext(Dispatchers.IO) { api().dashboard() }
            val itemsResponse = withContext(Dispatchers.IO) { api().listItems("") }
            _state.value = _state.value.copy(dashboard = response, items = itemsResponse["items"] as? List<Map<String, Any?>> ?: emptyList())
        } catch (e: Exception) { _state.value = _state.value.copy(message = e.message ?: "Gagal memuat dashboard") }
    }

    fun loadItems(query: String = "") = viewModelScope.launch {
        try { val r = withContext(Dispatchers.IO) { api().listItems(query) }; _state.value = _state.value.copy(items = r["items"] as? List<Map<String, Any?>> ?: emptyList(), message = "Data barang diperbarui") }
        catch (e: Exception) { _state.value = _state.value.copy(message = e.message ?: "Gagal memuat barang") }
    }

    fun lookupUnit(code: String) = viewModelScope.launch {
        try { val r = withContext(Dispatchers.IO) { api().lookupUnitV2(code) }; _state.value = _state.value.copy(unit = r["unit"] as? Map<String, Any?>, message = r["error"]?.toString() ?: "Unit ditemukan") }
        catch (e: Exception) { _state.value = _state.value.copy(unit = null, message = e.message ?: "Unit tidak ditemukan") }
    }

    fun loadCustomers(query: String = "") = viewModelScope.launch {
        try { val r = withContext(Dispatchers.IO) { api().customers(query) }; _state.value = _state.value.copy(customers = r["customers"] as? List<Map<String, Any?>> ?: emptyList()) }
        catch (e: Exception) { _state.value = _state.value.copy(message = e.message ?: "Gagal memuat pelanggan") }
    }

    fun loadSuppliers(query: String = "") = viewModelScope.launch {
        try { val r = withContext(Dispatchers.IO) { api().suppliers(query) }; _state.value = _state.value.copy(suppliers = r["suppliers"] as? List<Map<String, Any?>> ?: emptyList()) }
        catch (e: Exception) { _state.value = _state.value.copy(message = e.message ?: "Gagal memuat supplier") }
    }

    fun createItem(payload: Map<String, Any?>) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Menyimpan barang…")
        try { val r = withContext(Dispatchers.IO) { api().createItem(payload, UUID.randomUUID().toString()) }; if (r["ok"] != true) throw IllegalStateException(r["error"]?.toString() ?: "Gagal menyimpan barang"); _state.value = _state.value.copy(isBusy = false, message = "Barang berhasil ditambahkan"); loadItems("") }
        catch (e: java.io.IOException) { val id = withContext(Dispatchers.IO) { enqueueOperation(getApplication(), "items", "create", JSONObject(payload).toString()) }; _state.value = _state.value.copy(isBusy = false, message = "Koneksi terputus. Barang masuk antrean offline: $id"); refreshQueue() }
        catch (e: Exception) { _state.value = _state.value.copy(isBusy = false, message = e.message ?: "Gagal menyimpan barang") }
    }

    fun createCustomer(payload: Map<String, Any?>) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Menyimpan pelanggan…")
        try { val r = withContext(Dispatchers.IO) { api().createCustomer(payload, UUID.randomUUID().toString()) }; if (r["ok"] != true) throw IllegalStateException(r["error"]?.toString() ?: "Gagal menyimpan pelanggan"); _state.value = _state.value.copy(isBusy = false, message = "Pelanggan berhasil ditambahkan"); loadCustomers("") }
        catch (e: java.io.IOException) { val id = withContext(Dispatchers.IO) { enqueueOperation(getApplication(), "customers", "create", JSONObject(payload).toString()) }; _state.value = _state.value.copy(isBusy = false, message = "Koneksi terputus. Pelanggan masuk antrean offline: $id"); refreshQueue() }
        catch (e: Exception) { _state.value = _state.value.copy(isBusy = false, message = e.message ?: "Gagal menyimpan pelanggan") }
    }

    fun createCashMutation(payload: Map<String, Any?>) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Menyimpan mutasi kas…")
        try { val r = withContext(Dispatchers.IO) { api().createCashMutation(payload, UUID.randomUUID().toString()) }; if (r["ok"] != true) throw IllegalStateException(r["error"]?.toString() ?: "Mutasi gagal"); _state.value = _state.value.copy(isBusy = false, message = "Mutasi kas berhasil disimpan"); loadCash() }
        catch (e: java.io.IOException) { val id = withContext(Dispatchers.IO) { enqueueOperation(getApplication(), "cash", "create", JSONObject(payload).toString()) }; _state.value = _state.value.copy(isBusy = false, message = "Koneksi terputus. Mutasi kas masuk antrean offline: $id"); refreshQueue() }
        catch (e: Exception) { _state.value = _state.value.copy(isBusy = false, message = e.message ?: "Mutasi kas gagal") }
    }

    fun submitPurchase(payload: Map<String, Any?>) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Menyimpan pembelian…")
        try { val r = withContext(Dispatchers.IO) { api().createPurchase(payload, UUID.randomUUID().toString()) }; if (r["ok"] != true) throw IllegalStateException(r["error"]?.toString() ?: "Pembelian gagal"); _state.value = _state.value.copy(isBusy = false, message = "Pembelian berhasil • ${r["no_faktur"]} • Hutang Rp ${r["hutang"]}"); loadItems(""); loadCash(); loadSuppliers() }
        catch (e: Exception) { _state.value = _state.value.copy(isBusy = false, message = e.message ?: "Pembelian gagal") }
    }

    fun submitExpense(payload: Map<String, Any?>) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Menyimpan biaya…")
        try { val r = withContext(Dispatchers.IO) { api().createExpense(payload, UUID.randomUUID().toString()) }; if (r["ok"] != true) throw IllegalStateException(r["error"]?.toString() ?: "Biaya gagal"); _state.value = _state.value.copy(isBusy = false, message = "Biaya berhasil disimpan • ${r["referensi"]}"); loadCash() }
        catch (e: Exception) { _state.value = _state.value.copy(isBusy = false, message = e.message ?: "Biaya gagal") }
    }

    fun loadCash() = viewModelScope.launch {
        try { val r = withContext(Dispatchers.IO) { api().cashAccounts() }; _state.value = _state.value.copy(cashAccounts = r["accounts"] as? List<Map<String, Any?>> ?: emptyList()) }
        catch (e: Exception) { _state.value = _state.value.copy(message = e.message ?: "Gagal memuat kas") }
    }


    fun submitSale(payload: Map<String, Any?>) = viewModelScope.launch {
        _state.value = _state.value.copy(isBusy = true, message = "Menyimpan penjualan…")
        try {
            val key = payload["idempotency_key"]?.toString() ?: UUID.randomUUID().toString()
            val requestPayload = payload.filterKeys { it != "idempotency_key" }
            val result = withContext(Dispatchers.IO) { api().createSale(requestPayload, key) }
            if (result["ok"] != true) throw IllegalStateException(result["error"]?.toString() ?: "Penjualan gagal")
            _state.value = _state.value.copy(isBusy = false, message = "Transaksi berhasil • ${result["no_faktur"] ?: result["sale_id"]}")
            loadDashboardData()
            loadCash()
        } catch (e: Exception) {
            _state.value = _state.value.copy(isBusy = false, message = e.message ?: "Penjualan gagal")
        }
    }

    fun enqueue(module: String, action: String, payload: JSONObject) = viewModelScope.launch {
        val id = withContext(Dispatchers.IO) { enqueueOperation(getApplication(), module, action, payload.toString()) }
        refreshQueue()
        _state.value = _state.value.copy(message = "Operasi masuk antrean: $id")
    }

    fun refreshQueue() = viewModelScope.launch {
        val rows = withContext(Dispatchers.IO) { localDb.pendingDao().all() }
        val cursor = withContext(Dispatchers.IO) { localDb.cursorDao().get() ?: 0L }
        val inboxCount = withContext(Dispatchers.IO) { localDb.inboxDao().count() }
        _state.value = _state.value.copy(queue = rows, cursor = cursor, inboxCount = inboxCount)
    }

    fun syncEvents() = viewModelScope.launch {
        try {
            val after = withContext(Dispatchers.IO) { localDb.cursorDao().get() ?: 0L }
            val response = withContext(Dispatchers.IO) { api().eventsV2(after) }
            val next = (response["next_after_id"] as? Number)?.toLong() ?: after
            val events = response["events"] as? List<Map<String, Any?>> ?: emptyList()
            withContext(Dispatchers.IO) {
                // Persist every event locally before ACK/cursor advancement. This prevents
                // an acknowledged event from being lost if the app is terminated.
                val stored = events.mapNotNull { event ->
                    val id = (event["id"] as? Number)?.toLong() ?: 0L
                    if (id <= 0) null else SyncInboxEvent(
                        eventId = id,
                        entity = event["entity"]?.toString() ?: "unknown",
                        entityId = event["entity_id"]?.toString() ?: "",
                        operation = event["operation"]?.toString() ?: "unknown",
                        payloadJson = org.json.JSONObject(event["payload"] as? Map<*, *> ?: emptyMap<Any, Any>()).toString(),
                        createdAt = event["created_at"]?.toString() ?: ""
                    )
                }
                localDb.inboxDao().insertAll(stored)
                stored.forEach { api().ackV2(mapOf("event_id" to it.eventId)) }
                localDb.cursorDao().put(SyncCursor(value = next))
            }
            refreshQueue()
            _state.value = _state.value.copy(message = "Sinkronisasi event selesai (${events.size} event)")
        } catch (e: Exception) { _state.value = _state.value.copy(message = e.message ?: "Sinkronisasi gagal") }
    }

    fun onBarcodeScanned(value: String) {
        _state.value = _state.value.copy(lastBarcode = value)
        lookupUnit(value)
    }
}
