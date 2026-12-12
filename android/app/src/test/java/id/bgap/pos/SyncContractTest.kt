package id.bgap.pos

import id.bgap.pos.data.PendingOperation
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SyncContractTest {
    @Test fun everyPendingOperationHasStableUniqueIdentifiers() {
        val first = PendingOperation(module = "items", action = "create", payloadJson = "{}")
        val second = PendingOperation(module = "items", action = "create", payloadJson = "{}")
        assertNotEquals(first.operationId, second.operationId)
        assertNotEquals(first.idempotencyKey, second.idempotencyKey)
        assertEquals("pending", first.status)
        assertEquals(0, first.retryCount)
    }

    @Test fun retryBudgetIsFiveAttempts() {
        assertTrue(id.bgap.pos.data.SyncOperationWorker.MAX_RETRIES == 5)
    }
}
