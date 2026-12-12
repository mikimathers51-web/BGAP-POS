package id.bgap.pos.data

import android.content.Context
import androidx.room.*
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import java.util.UUID

@Entity(tableName = "pending_operations", indices = [Index("status"), Index("idempotencyKey", unique = true)])
data class PendingOperation(
    @PrimaryKey val operationId: String = UUID.randomUUID().toString(),
    val module: String,
    val action: String,
    val payloadJson: String,
    @ColumnInfo(defaultValue = "''") val idempotencyKey: String = UUID.randomUUID().toString(),
    val createdAt: Long = System.currentTimeMillis(),
    @ColumnInfo(defaultValue = "0") val updatedAt: Long = System.currentTimeMillis(),
    val status: String = "pending",
    @ColumnInfo(defaultValue = "0") val retryCount: Int = 0,
    val lastError: String? = null
)

@Entity(tableName = "sync_cursor")
data class SyncCursor(@PrimaryKey val key: String = "server_after_id", val value: Long = 0)

@Dao interface PendingDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE) suspend fun insert(row: PendingOperation)
    @Query("SELECT * FROM pending_operations ORDER BY createdAt DESC") suspend fun all(): List<PendingOperation>
    @Query("SELECT * FROM pending_operations WHERE operationId=:id LIMIT 1") suspend fun get(id: String): PendingOperation?
    @Query("SELECT * FROM pending_operations WHERE status IN ('pending','retrying') ORDER BY createdAt") suspend fun pending(): List<PendingOperation>
    @Query("UPDATE pending_operations SET status=:status, lastError=:error, updatedAt=:now WHERE operationId=:id") suspend fun setStatus(id: String, status: String, error: String?, now: Long = System.currentTimeMillis())
    @Query("UPDATE pending_operations SET retryCount=retryCount+1, status='retrying', lastError=:error, updatedAt=:now WHERE operationId=:id") suspend fun incrementRetry(id: String, error: String, now: Long = System.currentTimeMillis())
}

@Entity(tableName = "sync_inbox", indices = [Index("eventId", unique = true)])
data class SyncInboxEvent(@PrimaryKey val eventId: Long, val entity: String, val entityId: String, val operation: String, val payloadJson: String, val createdAt: String)

@Dao interface InboxDao {
    @Insert(onConflict = OnConflictStrategy.IGNORE) suspend fun insertAll(rows: List<SyncInboxEvent>)
    @Query("SELECT * FROM sync_inbox ORDER BY eventId DESC LIMIT 500") suspend fun recent(): List<SyncInboxEvent>
    @Query("SELECT COUNT(*) FROM sync_inbox") suspend fun count(): Int
}

@Dao interface CursorDao {
    @Query("SELECT value FROM sync_cursor WHERE `key`=:key LIMIT 1") suspend fun get(key: String = "server_after_id"): Long?
    @Insert(onConflict = OnConflictStrategy.REPLACE) suspend fun put(cursor: SyncCursor)
}

@Database(entities = [PendingOperation::class, SyncCursor::class, SyncInboxEvent::class], version = 3, exportSchema = false)
abstract class BgapLocalDb : RoomDatabase() {
    abstract fun pendingDao(): PendingDao
    abstract fun cursorDao(): CursorDao
    abstract fun inboxDao(): InboxDao
    companion object {
        private val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE pending_operations ADD COLUMN idempotencyKey TEXT NOT NULL DEFAULT ''")
                db.execSQL("UPDATE pending_operations SET idempotencyKey=lower(hex(randomblob(16))) WHERE idempotencyKey='' ")
                db.execSQL("ALTER TABLE pending_operations ADD COLUMN updatedAt INTEGER NOT NULL DEFAULT 0")
                db.execSQL("UPDATE pending_operations SET updatedAt=createdAt WHERE updatedAt=0")
                db.execSQL("ALTER TABLE pending_operations ADD COLUMN retryCount INTEGER NOT NULL DEFAULT 0")
                db.execSQL("CREATE UNIQUE INDEX IF NOT EXISTS index_pending_operations_idempotencyKey ON pending_operations(idempotencyKey)")
                db.execSQL("CREATE INDEX IF NOT EXISTS index_pending_operations_status ON pending_operations(status)")
                db.execSQL("CREATE TABLE IF NOT EXISTS sync_cursor (`key` TEXT NOT NULL, value INTEGER NOT NULL, PRIMARY KEY(`key`))")
            }
        }
        private val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("CREATE TABLE IF NOT EXISTS sync_inbox (eventId INTEGER NOT NULL PRIMARY KEY, entity TEXT NOT NULL, entityId TEXT NOT NULL, operation TEXT NOT NULL, payloadJson TEXT NOT NULL, createdAt TEXT NOT NULL)")
                db.execSQL("CREATE UNIQUE INDEX IF NOT EXISTS index_sync_inbox_eventId ON sync_inbox(eventId)")
            }
        }
        @Volatile private var INSTANCE: BgapLocalDb? = null
        fun get(context: Context): BgapLocalDb = INSTANCE ?: synchronized(this) {
            INSTANCE ?: Room.databaseBuilder(context.applicationContext, BgapLocalDb::class.java, "bgap_mobile.db")
                .addMigrations(MIGRATION_1_2, MIGRATION_2_3).build().also { INSTANCE = it }
        }
    }
}
