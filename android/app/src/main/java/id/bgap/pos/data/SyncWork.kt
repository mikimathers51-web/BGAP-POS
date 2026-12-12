package id.bgap.pos.data

import android.content.Context
import androidx.work.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

class SyncOperationWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val id = inputData.getString(KEY_OPERATION_ID) ?: return@withContext Result.failure()
        val db = BgapLocalDb.get(applicationContext)
        val row = db.pendingDao().get(id) ?: return@withContext Result.success()
        if (row.retryCount >= MAX_RETRIES) {
            db.pendingDao().setStatus(id, "failed", "Batas retry tercapai")
            return@withContext Result.failure()
        }
        try {
            val store = SecureSettingsStore(applicationContext)
            val config = ApiConfig().apply { baseUrl = store.serverUrl(); token = store.token(); deviceId = store.deviceId() }
            val result = createApi(config).submitOperation(
                mapOf("operation_id" to row.operationId, "module" to row.module, "action" to row.action,
                    "payload" to com.google.gson.Gson().fromJson(row.payloadJson, Map::class.java)),
                row.idempotencyKey
            )
            if (result["ok"] == true) {
                db.pendingDao().setStatus(id, "synced", null)
                Result.success()
            } else {
                val message = result["error"]?.toString() ?: "Server menolak operasi"
                db.pendingDao().incrementRetry(id, message)
                if (row.retryCount + 1 >= MAX_RETRIES) { db.pendingDao().setStatus(id, "failed", message); Result.failure() } else Result.retry()
            }
        } catch (e: Exception) {
            db.pendingDao().incrementRetry(id, e.message ?: "Koneksi gagal")
            if (row.retryCount + 1 >= MAX_RETRIES) { db.pendingDao().setStatus(id, "failed", e.message); Result.failure() } else Result.retry()
        }
    }
    companion object {
        const val KEY_OPERATION_ID = "operation_id"
        const val MAX_RETRIES = 5
        fun enqueue(context: Context, operationId: String) {
            val request = OneTimeWorkRequestBuilder<SyncOperationWorker>()
                .setInputData(workDataOf(KEY_OPERATION_ID to operationId))
                .setConstraints(Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build())
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .build()
            WorkManager.getInstance(context).enqueueUniqueWork("bgap-sync-$operationId", ExistingWorkPolicy.KEEP, request)
        }
    }
}

suspend fun enqueueOperation(context: Context, module: String, action: String, payloadJson: String): String {
    val row = PendingOperation(module = module, action = action, payloadJson = payloadJson)
    BgapLocalDb.get(context).pendingDao().insert(row)
    SyncOperationWorker.enqueue(context, row.operationId)
    return row.operationId
}
