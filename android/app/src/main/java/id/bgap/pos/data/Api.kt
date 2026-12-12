package id.bgap.pos.data

import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*
import okhttp3.OkHttpClient
import okhttp3.Interceptor
import java.util.UUID

/** API client. Base URL wajib diarahkan ke server BGAP melalui HTTPS/VPN pada produksi. */
data class ApiResult(val ok: Boolean, val error: String? = null)
data class ItemDto(val id: Long, val kode: String, val nama: String, val stok: Int = 0, val harga_jual: Double = 0.0)
data class ItemsResponse(val ok: Boolean, val items: List<ItemDto> = emptyList())
data class UnitResponse(val ok: Boolean, val unit: Map<String, Any?>? = null, val error: String? = null)
data class GenericPayload(val values: Map<String, Any?>)

interface BgapApi {
    @GET("api/v1/health") suspend fun health(): Map<String, Any?>
    @POST("api/v2/auth/login") suspend fun login(@Body body: Map<String, String>): Map<String, Any?>
    @POST("api/v2/auth/logout") suspend fun logout(): Map<String, Any?>
    @GET("api/v2/dashboard") suspend fun dashboard(): Map<String, Any?>
    @GET("api/v2/items") suspend fun listItems(@Query("q") q: String = ""): Map<String, Any?>
    @POST("api/v2/items") suspend fun createItem(@Body body: Map<String, Any?>, @Header("Idempotency-Key") key: String): Map<String, Any?>
    @PUT("api/v2/items/{id}") suspend fun updateItem(@Path("id") id: Long, @Body body: Map<String, Any?>): Map<String, Any?>
    @DELETE("api/v2/items/{id}") suspend fun deleteItem(@Path("id") id: Long): Map<String, Any?>
    @GET("api/v2/units/lookup") suspend fun lookupUnitV2(@Query("code") code: String): Map<String, Any?>
    @GET("api/v2/customers") suspend fun customers(@Query("q") q: String = ""): Map<String, Any?>
    @GET("api/v2/suppliers") suspend fun suppliers(@Query("q") q: String = ""): Map<String, Any?>
    @POST("api/v2/customers") suspend fun createCustomer(@Body body: Map<String, Any?>, @Header("Idempotency-Key") key: String): Map<String, Any?>
    @PUT("api/v2/customers/{id}") suspend fun updateCustomer(@Path("id") id: Long, @Body body: Map<String, Any?>): Map<String, Any?>
    @DELETE("api/v2/customers/{id}") suspend fun deleteCustomer(@Path("id") id: Long): Map<String, Any?>
    @GET("api/v2/cash") suspend fun cashAccounts(): Map<String, Any?>
    @POST("api/v2/cash/mutations") suspend fun createCashMutation(@Body body: Map<String, Any?>, @Header("Idempotency-Key") key: String): Map<String, Any?>
    @POST("api/v2/sales") suspend fun createSale(@Body payload: Map<String, Any?>, @Header("Idempotency-Key") idempotencyKey: String): Map<String, Any?>
    @POST("api/v2/purchases") suspend fun createPurchase(@Body payload: Map<String, Any?>, @Header("Idempotency-Key") idempotencyKey: String): Map<String, Any?>
    @POST("api/v2/expenses") suspend fun createExpense(@Body payload: Map<String, Any?>, @Header("Idempotency-Key") idempotencyKey: String): Map<String, Any?>
    @POST("api/v2/sync/operations") suspend fun submitOperation(@Body payload: Map<String, Any?>, @Header("Idempotency-Key") idempotencyKey: String): Map<String, Any?>
    @GET("api/v2/sync/events") suspend fun eventsV2(@Query("after_id") afterId: Long, @Query("limit") limit: Int = 100): Map<String, Any?>
    @POST("api/v2/sync/ack") suspend fun ackV2(@Body body: Map<String, Long>): Map<String, Any?>
    @GET("api/v1/catalog/items") suspend fun items(@Query("q") q: String = ""): ItemsResponse
    @GET("api/v1/units/lookup") suspend fun lookupUnit(@Query("code") code: String): UnitResponse
    @GET("api/v1/sync/events") suspend fun events(@Query("after_id") afterId: Long, @Query("limit") limit: Int = 100): Map<String, Any?>
    @POST("api/v1/sync/ack") suspend fun ack(@Body body: Map<String, Long>): ApiResult
    // Endpoint bisnis v2 akan diaktifkan setelah backend desktop memiliki transaksi API atomik.
    @GET("api/v2/{module}") suspend fun listModule(@Path("module") module: String, @QueryMap filters: Map<String, String> = emptyMap()): Map<String, Any?>
    @POST("api/v2/{module}") suspend fun createModule(@Path("module") module: String, @Body payload: GenericPayload): Map<String, Any?>
    @PUT("api/v2/{module}/{id}") suspend fun updateModule(@Path("module") module: String, @Path("id") id: Long, @Body payload: GenericPayload): Map<String, Any?>
    @DELETE("api/v2/{module}/{id}") suspend fun deleteModule(@Path("module") module: String, @Path("id") id: Long): Map<String, Any?>
}

class ApiConfig {
    var baseUrl: String = "https://10.0.2.2:8765/"
    var token: String = ""
    var deviceId: String = UUID.randomUUID().toString()
}

fun createApi(config: ApiConfig): BgapApi {
    val auth = Interceptor { chain ->
        val req = chain.request().newBuilder()
            .header("Authorization", "Bearer ${config.token}")
            .header("X-BGAP-Device", config.deviceId)
            .header("X-BGAP-Device-Name", "BGAP Android")
            .header("X-BGAP-Platform", "Android")
            .build()
        chain.proceed(req)
    }
    val client = OkHttpClient.Builder().addInterceptor(auth).build()
    return Retrofit.Builder().baseUrl(config.baseUrl).client(client)
        .addConverterFactory(GsonConverterFactory.create()).build().create(BgapApi::class.java)
}
