package com.cono.aftersales.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.DeserializationStrategy
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class ApiClient @Inject constructor(private val session: SessionStore) {
    private val json = Json {
        ignoreUnknownKeys = true
        coerceInputValues = true
        explicitNulls = false
    }

    private val client = OkHttpClient.Builder()
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(60, TimeUnit.SECONDS)
        .build()

    private fun apiUrl(path: String): String =
        session.serverUrl.trimEnd('/') + "/api/" + path.trimStart('/')

    private fun request(
        path: String,
        method: String,
        auth: Boolean,
        body: JsonElement?,
        query: Map<String, String>,
    ): Request {
        val url = apiUrl(path).toHttpUrlOrNull()
            ?.newBuilder()
            ?.apply { query.forEach { (key, value) -> addQueryParameter(key, value) } }
            ?.build()
            ?: error("无效的服务器地址")

        val builder = Request.Builder().url(url)
        if (auth) {
            session.accessToken?.let { builder.header("Authorization", "Bearer $it") }
        }
        when (method) {
            "GET" -> builder.get()
            "DELETE" -> if (body != null) builder.delete(body.toString().toRequestBody(JSON)) else builder.delete()
            else -> builder.method(method, (body ?: JsonNull).toString().toRequestBody(JSON))
        }
        return builder.build()
    }

    private fun execute(request: Request): JsonElement {
        client.newCall(request).execute().use { response ->
            val text = response.body?.string().orEmpty()
            if (response.code == 401) {
                session.clearSession()
                session.notifyExpired()
                throw ApiException(401, "登录已过期，请重新登录")
            }
            if (!response.isSuccessful) {
                val message = runCatching {
                    val obj = json.parseToJsonElement(text) as? JsonObject
                    obj?.get("detail")?.jsonPrimitive?.content
                        ?: obj?.get("message")?.jsonPrimitive?.content
                        ?: obj?.get("error")?.jsonPrimitive?.content
                }.getOrNull() ?: "请求失败（${response.code}）"
                throw ApiException(response.code, message)
            }
            if (text.isBlank()) return JsonNull
            return json.parseToJsonElement(text)
        }
    }

    suspend fun get(
        path: String,
        auth: Boolean = true,
        query: Map<String, String> = emptyMap(),
    ): JsonElement = withContext(Dispatchers.IO) {
        execute(request(path, "GET", auth, null, query))
    }

    suspend fun post(
        path: String,
        body: JsonElement = JsonObject(emptyMap()),
        auth: Boolean = true,
    ): JsonElement = withContext(Dispatchers.IO) {
        execute(request(path, "POST", auth, body, emptyMap()))
    }

    suspend fun patch(path: String, body: JsonElement, auth: Boolean = true): JsonElement =
        withContext(Dispatchers.IO) {
            execute(request(path, "PATCH", auth, body, emptyMap()))
        }

    suspend fun put(path: String, body: JsonElement, auth: Boolean = true): JsonElement =
        withContext(Dispatchers.IO) {
            execute(request(path, "PUT", auth, body, emptyMap()))
        }

    suspend fun delete(
        path: String,
        body: JsonElement? = null,
        auth: Boolean = true,
    ): JsonElement = withContext(Dispatchers.IO) {
        execute(request(path, "DELETE", auth, body, emptyMap()))
    }

    suspend fun uploadAvatar(bytes: ByteArray, fileName: String, mime: String): JsonElement =
        withContext(Dispatchers.IO) {
            val body = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart("file", fileName, bytes.toRequestBody(mime.toMediaTypeOrNull()))
                .build()
            val builder = Request.Builder().url(apiUrl("user/avatar/")).post(body)
            session.accessToken?.let { builder.header("Authorization", "Bearer $it") }
            execute(builder.build())
        }

    suspend fun uploadProductImage(
        productId: String,
        bytes: ByteArray,
        fileName: String,
        mime: String,
    ): JsonElement = withContext(Dispatchers.IO) {
        val body = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart("file", fileName, bytes.toRequestBody(mime.toMediaTypeOrNull()))
            .build()
        val builder = Request.Builder().url(apiUrl("product/$productId/images/")).post(body)
        session.accessToken?.let { builder.header("Authorization", "Bearer $it") }
        execute(builder.build())
    }

    suspend fun systemAvatars(): List<String> = withContext(Dispatchers.IO) {
        val url = session.serverUrl.trimEnd('/') + "/QQimage/manifest.json"
        val text = client.newCall(Request.Builder().url(url).get().build()).execute().use {
            it.body?.string().orEmpty()
        }
        json.decodeFromString(ListSerializer(String.serializer()), text)
    }

    suspend fun uploadProjectFile(
        contractId: String,
        folder: String,
        bytes: ByteArray,
        fileName: String,
        mime: String,
        overwrite: Boolean = false,
    ): JsonElement = withContext(Dispatchers.IO) {
        val body = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart("contract", contractId)
            .addFormDataPart("folder", folder)
            .addFormDataPart("overwrite", if (overwrite) "1" else "0")
            .addFormDataPart("file", fileName, bytes.toRequestBody(mime.toMediaTypeOrNull()))
            .build()
        val builder = Request.Builder().url(apiUrl("project-document/upload/")).post(body)
        session.accessToken?.let { builder.header("Authorization", "Bearer $it") }
        execute(builder.build())
    }

    suspend fun downloadProjectDocument(id: String): ByteArray = withContext(Dispatchers.IO) {
        val builder = Request.Builder().url(apiUrl("project-document/$id/download/")).get()
        session.accessToken?.let { builder.header("Authorization", "Bearer $it") }
        client.newCall(builder.build()).execute().use { response ->
            if (response.code == 401) {
                session.clearSession()
                session.notifyExpired()
                throw ApiException(401, "登录已过期，请重新登录")
            }
            if (!response.isSuccessful) {
                val text = response.body?.string().orEmpty()
                val message = runCatching {
                    val obj = json.parseToJsonElement(text) as? JsonObject
                    obj?.get("detail")?.jsonPrimitive?.content
                }.getOrNull() ?: "下载失败（${response.code}）"
                throw ApiException(response.code, message)
            }
            response.body?.bytes() ?: ByteArray(0)
        }
    }

    suspend fun <T> getAs(
        path: String,
        deserializer: DeserializationStrategy<T>,
        auth: Boolean = true,
        query: Map<String, String> = emptyMap(),
    ): T = json.decodeFromJsonElement(deserializer, get(path, auth, query))

    suspend fun captcha(): CaptchaResponse =
        getAs("auth/captcha/", CaptchaResponse.serializer(), auth = false)

    suspend fun login(
        username: String,
        password: String,
        captchaKey: String,
        captchaCode: String,
    ): LoginResponse {
        val body = buildJsonObject {
            put("username", username)
            put("password", password)
            put("captcha_key", captchaKey)
            put("captcha_code", captchaCode)
        }
        return json.decodeFromJsonElement(LoginResponse.serializer(), post("auth/login/", body, auth = false))
    }

    suspend fun page(
        path: String,
        page: Int,
        pageSize: Int,
        searchKey: String?,
        search: String,
    ): Paginated<JsonElement> {
        val query = mutableMapOf(
            "page" to page.toString(),
            "page_size" to pageSize.toString(),
        )
        if (search.isNotBlank() && searchKey != null) query[searchKey] = search
        val element = get(path, query = query)
        if (element is JsonArray) {
            return Paginated(count = element.size, results = element.toList())
        }
        return json.decodeFromJsonElement(Paginated.serializer(JsonElement.serializer()), element)
    }

    companion object {
        private val JSON = "application/json; charset=utf-8".toMediaType()
    }
}
