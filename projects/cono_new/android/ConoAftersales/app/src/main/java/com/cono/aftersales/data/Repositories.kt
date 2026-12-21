package com.cono.aftersales.data

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import javax.inject.Inject
import javax.inject.Singleton

data class PageResult(val records: List<AdminRecord>, val total: Int)

@Singleton
class ConoRepository @Inject constructor(
    private val api: ApiClient,
    val session: SessionStore,
) {
    suspend fun captcha(): CaptchaResponse = api.captcha()

    suspend fun login(
        username: String,
        password: String,
        captchaKey: String,
        captchaCode: String,
    ): LoginResponse = api.login(username, password, captchaKey, captchaCode)

    suspend fun list(module: ModuleDefinition, page: Int, search: String): PageResult {
        val endpoint = module.endpoint ?: return PageResult(emptyList(), 0)
        val response = api.page(endpoint, page, 20, module.searchKey, search)
        return PageResult(response.results.map { AdminRecord.fromJson(it) }, response.count)
    }

    suspend fun record(module: ModuleDefinition, id: String): AdminRecord {
        val endpoint = module.endpoint ?: error("该模块不支持详情")
        return AdminRecord.fromJson(api.get("$endpoint$id/"))
    }

    suspend fun create(module: ModuleDefinition, payload: JsonObject): JsonElement {
        val endpoint = module.endpoint ?: error("该模块不支持新增")
        return api.post(endpoint, payload)
    }

    suspend fun update(module: ModuleDefinition, id: String, payload: JsonObject): JsonElement {
        val endpoint = module.endpoint ?: error("该模块不支持编辑")
        return api.patch("$endpoint$id/", payload)
    }

    suspend fun delete(module: ModuleDefinition, id: String) {
        val endpoint = module.endpoint ?: error("该模块不支持删除")
        api.delete("$endpoint$id/")
    }

    suspend fun options(source: OptionSource): List<OptionItem> {
        val path = when (source) {
            OptionSource.Users -> "user/options/"
            OptionSource.Departments -> "department/"
            OptionSource.Roles -> "auth-role/"
            OptionSource.Categories -> "productcategory/"
            OptionSource.Warehouses -> "warehouse/"
            OptionSource.Customers -> "customer/"
            OptionSource.Products -> "product/"
            OptionSource.Contracts -> "contract/"
            OptionSource.Services -> "service/"
            OptionSource.Plans -> "plan/"
            OptionSource.Static -> return emptyList()
        }
        val element = api.get(path, query = mapOf("page_size" to "500"))
        val array = when (element) {
            is JsonArray -> element
            is JsonObject -> element["results"] as? JsonArray ?: JsonArray(emptyList())
            else -> JsonArray(emptyList())
        }
        return array.mapNotNull { item ->
            val obj = item as? JsonObject ?: return@mapNotNull null
            val id = obj["id"]?.jsonPrimitive?.contentOrNull
                ?: obj["key"]?.jsonPrimitive?.contentOrNull
                ?: return@mapNotNull null
            val label = obj["username"]?.jsonPrimitive?.contentOrNull
                ?: obj["name"]?.jsonPrimitive?.contentOrNull
                ?: obj["title"]?.jsonPrimitive?.contentOrNull
                ?: obj["company_name"]?.jsonPrimitive?.contentOrNull
                ?: obj["model"]?.jsonPrimitive?.contentOrNull
                ?: obj["contract_number"]?.jsonPrimitive?.contentOrNull
                ?: obj["service_number"]?.jsonPrimitive?.contentOrNull
                ?: obj["plan_number"]?.jsonPrimitive?.contentOrNull
                ?: id
            OptionItem(id, label)
        }
    }

    suspend fun home(): JsonElement = api.get("home/")

    suspend fun projectProgress(): JsonElement =
        api.get("project-progress/", query = mapOf("all" to "1"))

    suspend fun powerModelBootstrap(): JsonElement = api.get("power-model/bootstrap/")

    suspend fun powerModelPreview(payload: JsonObject): JsonElement =
        api.post("power-model/preview/", payload)

    suspend fun powerModelRecords(): JsonElement =
        api.get("power-model/records/", query = mapOf("page_size" to "100"))

    suspend fun savePowerModel(payload: JsonObject): JsonElement =
        api.post("power-model/records/", payload)

    suspend fun powerModelAttachments(industry: String): JsonElement =
        api.get(
            "power-model/config/attachments/",
            query = mapOf(
                "industry" to industry,
                "active" to "1",
                "page_size" to "500",
            ),
        )

    suspend fun databaseInfo(): JsonElement = api.get("database/info/")

    suspend fun databaseTest(target: String): JsonElement =
        api.post("database/test/", buildJsonObject { put("target", target) })

    suspend fun databaseSwitch(target: String, rootPassword: String, force: Boolean): JsonElement =
        api.post("database/switch/", buildJsonObject {
            put("target", target)
            put("root_password", rootPassword)
            put("force", force)
        })

    suspend fun contractCharts(): JsonElement = api.get("contract/charts/")

    suspend fun accounts(keyword: String): JsonElement =
        api.get("contract/ar/", query = if (keyword.isBlank()) emptyMap() else mapOf("customer_name" to keyword))

    suspend fun profileOptions(): JsonElement = api.get("user/profile-options/")

    suspend fun me(): JsonElement = api.get("user/me/")

    suspend fun updateProfile(payload: JsonObject): JsonElement = api.post("user/profile/", payload)

    suspend fun uploadAvatar(bytes: ByteArray, fileName: String, mime: String): JsonElement =
        api.uploadAvatar(bytes, fileName, mime)

    suspend fun uploadProductImage(
        productId: String,
        bytes: ByteArray,
        fileName: String,
        mime: String,
    ): JsonElement = api.uploadProductImage(productId, bytes, fileName, mime)

    suspend fun deleteProductImage(productId: String, imageId: Int): JsonElement =
        api.delete("product/$productId/images/$imageId/")

    suspend fun systemAvatars(): List<String> = api.systemAvatars()

    suspend fun changePassword(old: String, new: String): JsonElement =
        api.post("auth/change-password/", buildJsonObject {
            put("old_password", old)
            put("new_password", new)
        })

    suspend fun resetPassword(userId: String): JsonElement =
        api.post("user/$userId/reset-password/", JsonObject(emptyMap()))

    suspend fun userPermission(userId: String): JsonElement = api.get("user/$userId/permission/")

    suspend fun saveUserPermission(userId: String, payload: JsonObject): JsonElement =
        api.post("user/$userId/permission/", payload)

    suspend fun rolePermissionOptions(): JsonElement = api.get("auth-role/permission-options/")

    suspend fun role(roleId: String): JsonElement = api.get("auth-role/$roleId/")

    suspend fun saveRole(roleId: String, payload: JsonObject): JsonElement =
        api.put("auth-role/$roleId/", payload)

    suspend fun company(): JsonElement = api.get("company/")

    suspend fun saveCompany(payload: JsonObject): JsonElement = api.post("company/", payload)

    suspend fun systemSetting(): JsonElement = api.get("system-setting/")

    suspend fun saveSystemSetting(payload: JsonObject): JsonElement =
        api.patch("system-setting/1/", payload)

    suspend fun projectContracts(): List<ProjectContract> {
        val element = api.get("project-folder/contracts/")
        return jsonArray(element).mapNotNull { item ->
            val obj = item as? JsonObject ?: return@mapNotNull null
            val id = obj.string("id") ?: return@mapNotNull null
            ProjectContract(
                id = id,
                number = obj.string("contract_number").orEmpty(),
                customer = obj.string("customer_name").orEmpty(),
            )
        }
    }

    suspend fun projectRoot(contractId: String): ProjectFolder? {
        val element = api.get(
            "project-folder/root/",
            query = mapOf("contract" to contractId),
        )
        return (element as? JsonObject)?.toProjectFolder()
    }

    suspend fun projectChildren(contractId: String, folder: String): List<ProjectFolder> {
        val element = api.get(
            "project-folder/children/",
            query = mapOf("contract" to contractId, "folder" to folder),
        )
        return jsonArray(element).mapNotNull { (it as? JsonObject)?.toProjectFolder() }
    }

    suspend fun projectDocuments(contractId: String, folder: String): List<ProjectDocument> {
        val element = api.get(
            "project-document/",
            query = mapOf(
                "contract" to contractId,
                "folder" to folder,
                "page_size" to "500",
            ),
        )
        return jsonArray(element).mapNotNull { (it as? JsonObject)?.toProjectDocument() }
    }

    suspend fun scanProjectFiles(contractId: String) {
        api.post(
            "project-document/scan/",
            buildJsonObject { put("contract", contractId) },
        )
    }

    suspend fun createProjectFolder(contractId: String, parent: String, name: String) {
        api.post(
            "project-folder/",
            buildJsonObject {
                put("contract", contractId)
                put("parent", parent)
                put("name", name)
            },
        )
    }

    suspend fun deleteProjectFolder(id: String) {
        api.delete("project-folder/$id/")
    }

    suspend fun deleteProjectDocument(id: String) {
        api.delete("project-document/$id/")
    }

    suspend fun uploadProjectFile(
        contractId: String,
        folder: String,
        bytes: ByteArray,
        fileName: String,
        mime: String,
    ): JsonElement = api.uploadProjectFile(contractId, folder, bytes, fileName, mime)

    suspend fun downloadProjectDocument(id: String): ByteArray =
        api.downloadProjectDocument(id)

    suspend fun backups(): JsonElement = api.get("backup/list/")

    suspend fun createBackup(): JsonElement = api.post("backup/create/")

    suspend fun deleteBackup(name: String): JsonElement =
        api.delete("backup/delete/", buildJsonObject { put("name", name) })

    suspend fun restoreBackup(name: String): JsonElement =
        api.post("backup/restore/", buildJsonObject { put("name", name) })

    suspend fun restoreStatus(jobId: String): JsonElement =
        api.get("backup/restore/status/", query = mapOf("job_id" to jobId))

private fun jsonArray(element: JsonElement): List<JsonElement> = when (element) {
    is JsonArray -> element.toList()
    is JsonObject -> (element["results"] as? JsonArray)?.toList() ?: emptyList()
    else -> emptyList()
}

private fun JsonObject.string(key: String): String? =
    (this[key] as? JsonPrimitive)?.contentOrNull

private fun JsonObject.int(key: String): Int? =
    (this[key] as? JsonPrimitive)?.contentOrNull?.toIntOrNull()

private fun JsonObject.long(key: String): Long? =
    (this[key] as? JsonPrimitive)?.contentOrNull?.toLongOrNull()

private fun JsonObject.bool(key: String): Boolean =
    (this[key] as? JsonPrimitive)?.booleanOrNull ?: false

private fun JsonObject.toProjectFolder(): ProjectFolder? {
    val id = string("id") ?: return null
    return ProjectFolder(
        id = id,
        name = string("name").orEmpty().ifBlank { "未命名" },
        relativePath = string("relative_path").orEmpty(),
        parentPath = string("parent_path").orEmpty(),
        isSystem = bool("is_system"),
        fileCount = int("file_count") ?: 0,
    )
}

private fun JsonObject.toProjectDocument(): ProjectDocument? {
    val id = string("id") ?: return null
    return ProjectDocument(
        id = id,
        filename = string("filename").orEmpty().ifBlank { "未命名文件" },
        size = long("size") ?: 0L,
        mtime = string("mtime").orEmpty(),
        missing = bool("missing"),
        folderPath = string("folder_path").orEmpty(),
    )
}
}
