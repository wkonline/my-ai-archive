package com.cono.aftersales.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive

@Serializable
data class UserInfo(
    val id: Int = 0,
    val username: String = "",
    val name: String? = null,
    val role: String = "",
    @SerialName("role_display") val roleDisplay: String? = null,
    val department: String? = null,
    val avatar: String? = null,
    val permissions: List<String> = emptyList(),
) {
    val displayName: String
        get() = name?.takeIf { it.isNotBlank() } ?: username.ifBlank { "未登录" }

    val roleLabel: String
        get() = roleDisplay?.takeIf { it.isNotBlank() } ?: role

    val isAdmin: Boolean get() = role == "admin"

    fun can(code: String): Boolean = isAdmin || permissions.contains(code)

    fun canAny(codes: List<String>): Boolean = isAdmin || codes.any { permissions.contains(it) }
}

@Serializable
data class LoginResponse(
    val access: String,
    val refresh: String = "",
    val user: UserInfo,
)

@Serializable
data class CaptchaResponse(val key: String, val image: String)

@Serializable
data class Paginated<T>(
    val count: Int = 0,
    val next: String? = null,
    val previous: String? = null,
    val results: List<T> = emptyList(),
)

class ApiException(val status: Int, override val message: String) : Exception(message)

data class AdminRecord(val id: String, val values: Map<String, JsonElement>) {
    fun string(key: String): String {
        val value = values[key] ?: return ""
        return when (value) {
            JsonNull -> ""
            is JsonPrimitive -> when {
                value.isString -> value.content
                value.booleanOrNull != null -> if (value.booleanOrNull == true) "是" else "否"
                else -> value.content
            }
            is JsonArray -> {
                val names = value.mapNotNull { item ->
                    val obj = item as? JsonObject
                    obj?.get("name")?.jsonPrimitive?.contentOrNull
                        ?: obj?.get("title")?.jsonPrimitive?.contentOrNull
                }
                if (names.isNotEmpty()) names.joinToString("、") else value.size.toString()
            }
            is JsonObject -> value.toString()
            else -> ""
        }
    }

    fun int(key: String): Int = (values[key] as? JsonPrimitive)?.intOrNull ?: 0

    fun double(key: String): Double = (values[key] as? JsonPrimitive)?.doubleOrNull ?: 0.0

    companion object {
        fun fromJson(element: JsonElement): AdminRecord {
            val obj = element as? JsonObject ?: return AdminRecord("", emptyMap())
            val id = obj["id"]?.jsonPrimitive?.contentOrNull ?: ""
            return AdminRecord(id, obj.entries.associate { it.key to it.value })
        }
    }
}

data class ProductImageItem(val id: Int, val url: String)

data class ProjectContract(
    val id: String,
    val number: String,
    val customer: String,
) {
    val displayTitle: String
        get() = if (customer.isBlank()) number else "$number · $customer"
}

data class ProjectFolder(
    val id: String,
    val name: String,
    val relativePath: String,
    val parentPath: String,
    val isSystem: Boolean,
    val fileCount: Int,
)

data class ProjectDocument(
    val id: String,
    val filename: String,
    val size: Long,
    val mtime: String,
    val missing: Boolean,
    val folderPath: String,
)

enum class FieldKind { Text, Password, Multiline, Number, Date, Toggle, Picker }

enum class OptionSource {
    Users, Departments, Roles, Categories, Warehouses, Customers, Products, Contracts, Services, Plans, Static
}

data class OptionItem(val id: String, val label: String)

data class FieldDefinition(
    val key: String,
    val label: String,
    val kind: FieldKind = FieldKind.Text,
    val required: Boolean = false,
    val placeholder: String? = null,
    val optionSource: OptionSource = OptionSource.Static,
    val options: List<OptionItem> = emptyList(),
    val readOnlyOnEdit: Boolean = false,
)

data class ColumnDefinition(val key: String, val title: String)

enum class ModuleCategory(val label: String, val icon: String) {
    Basic("基础资料", "grid"),
    Business("业务单据", "briefcase"),
    Production("生产交付", "factory"),
    Service("售后服务", "build"),
    System("系统设置", "settings"),
}

data class ModuleDefinition(
    val key: String,
    val title: String,
    val subtitle: String,
    val category: ModuleCategory,
    val endpoint: String?,
    val permissionCodes: List<String> = emptyList(),
    val columns: List<ColumnDefinition> = emptyList(),
    val fields: List<FieldDefinition> = emptyList(),
    val searchKey: String? = "search",
    val canCreate: Boolean = true,
    val canEdit: Boolean = true,
    val canDelete: Boolean = true,
    val customScreen: String? = null,
) {
    fun visible(user: UserInfo?): Boolean =
        user != null && (permissionCodes.isEmpty() || permissionCodes.any { user.can(it) })
}
