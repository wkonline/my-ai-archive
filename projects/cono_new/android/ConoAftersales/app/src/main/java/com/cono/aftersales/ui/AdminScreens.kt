package com.cono.aftersales.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.BusinessCenter
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Restore
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.AdminRecord
import com.cono.aftersales.data.ConoRepository
import com.cono.aftersales.data.OptionItem
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import javax.inject.Inject

data class PermissionItem(
    val code: String,
    val label: String,
    val title: String? = null,
    val url: String? = null,
)

data class PermissionGroup(val name: String, val items: List<PermissionItem>)

private fun parseGroups(element: JsonElement?, labelKey: String): List<PermissionGroup> {
    val array = when (element) {
        is JsonArray -> element
        is JsonObject -> element["results"] as? JsonArray ?: JsonArray(emptyList())
        else -> JsonArray(emptyList())
    }
    return array.mapNotNull { groupElement ->
        val group = groupElement as? JsonObject ?: return@mapNotNull null
        val name = group["name"]?.jsonPrimitive?.contentOrNull ?: ""
        val items = (group["items"] as? JsonArray)?.mapNotNull { itemElement ->
            val item = itemElement as? JsonObject ?: return@mapNotNull null
            if (labelKey == "title") {
                val title = item["title"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                PermissionItem(title, title, title, item["url"]?.jsonPrimitive?.contentOrNull)
            } else {
                val code = item["code"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                PermissionItem(code, item["label"]?.jsonPrimitive?.contentOrNull ?: code)
            }
        } ?: emptyList()
        if (items.isEmpty()) null else PermissionGroup(name, items)
    }
}

private fun stringSet(element: JsonElement?): Set<String> =
    (element as? JsonArray)?.mapNotNull { (it as? JsonPrimitive)?.contentOrNull }?.toSet() ?: emptySet()

@HiltViewModel
class CompanyViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    val fields = listOf(
        "company_name" to "公司名称",
        "tax_number" to "税号",
        "bank_name" to "开户行",
        "bank_account" to "银行账号",
        "bank_code" to "银行行号",
        "phone" to "电话",
        "address" to "地址",
        "fax" to "传真",
        "email" to "邮箱",
        "website" to "网址",
    )
    var values by mutableStateOf<Map<String, String>>(emptyMap())
        private set
    var loading by mutableStateOf(true)
        private set
    var saving by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var saved by mutableStateOf(false)
        private set

    init {
        load()
    }

    private fun load() {
        viewModelScope.launch {
            try {
                val json = repo.company() as? JsonObject
                values = fields.associate { (key, _) -> key to (json?.get(key)?.jsonPrimitive?.contentOrNull ?: "") }
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun set(key: String, value: String) {
        values = values + (key to value)
    }

    fun save() {
        if (saving) return
        saving = true
        error = null
        viewModelScope.launch {
            try {
                repo.saveCompany(buildJsonObject {
                    fields.forEach { (key, _) -> put(key, values[key] ?: "") }
                })
                saved = true
            } catch (e: Exception) {
                error = e.message ?: "保存失败"
            } finally {
                saving = false
            }
        }
    }
}

@Composable
fun CompanyScreen(onBack: () -> Unit, viewModel: CompanyViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onBack()
    }
    PageScaffold(
        title = "公司信息",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.save() }, enabled = !viewModel.saving && !viewModel.loading) {
                if (viewModel.saving) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("保存")
            }
        },
    ) { padding ->
        if (viewModel.loading) {
            LoadingView()
        } else {
            Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())
                    .background(pageGradientBrush()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                SectionCard("公司信息", Icons.Filled.BusinessCenter) {
                    viewModel.fields.forEach { (key, label) ->
                        IOSFormField(
                            label = label,
                            value = viewModel.values[key] ?: "",
                            onValueChange = { viewModel.set(key, it) },
                        )
                    }
                }
            }
        }
    }
}

@HiltViewModel
class SystemSettingViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var title by mutableStateOf("")
    var pageSize by mutableStateOf("50")
    var loading by mutableStateOf(true)
        private set
    var saving by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var saved by mutableStateOf(false)
        private set

    init {
        load()
    }

    private fun load() {
        viewModelScope.launch {
            try {
                val json = repo.systemSetting() as? JsonObject
                val obj = (json?.get("results") as? JsonArray)?.firstOrNull() as? JsonObject ?: json
                title = obj?.get("site_title")?.jsonPrimitive?.contentOrNull ?: ""
                pageSize = obj?.get("page_size")?.jsonPrimitive?.contentOrNull ?: "50"
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun save() {
        if (saving) return
        saving = true
        error = null
        viewModelScope.launch {
            try {
                repo.saveSystemSetting(buildJsonObject {
                    put("site_title", title)
                    put("page_size", pageSize.toIntOrNull() ?: 50)
                })
                saved = true
            } catch (e: Exception) {
                error = e.message ?: "保存失败"
            } finally {
                saving = false
            }
        }
    }
}

@Composable
fun SystemSettingScreen(onBack: () -> Unit, viewModel: SystemSettingViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onBack()
    }
    PageScaffold(
        title = "基本设置",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.save() }, enabled = !viewModel.saving && !viewModel.loading) {
                if (viewModel.saving) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("保存")
            }
        },
    ) { padding ->
        if (viewModel.loading) {
            LoadingView()
        } else {
            Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())
                    .background(pageGradientBrush()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                SectionCard("基本设置", Icons.Filled.Settings) {
                    IOSFormField("网站标题", viewModel.title, { viewModel.title = it })
                    IOSFormField(
                        "列表每页条数",
                        viewModel.pageSize,
                        { viewModel.pageSize = it },
                        keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = KeyboardType.Number),
                    )
                }
            }
        }
    }
}

@HiltViewModel
class BackupViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var backups by mutableStateOf<List<AdminRecord>>(emptyList())
        private set
    var loading by mutableStateOf(true)
        private set
    var busy by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var message by mutableStateOf<String?>(null)
        private set
    var dbInfo by mutableStateOf<JsonObject?>(null)
        private set
    var testingTarget by mutableStateOf<String?>(null)
        private set
    var switching by mutableStateOf(false)
        private set

    init {
        load()
    }

    fun load() {
        loading = true
        error = null
        viewModelScope.launch {
            try {
                val json = repo.backups()
                val array = when (json) {
                    is JsonArray -> json
                    is JsonObject -> json["results"] as? JsonArray ?: JsonArray(emptyList())
                    else -> JsonArray(emptyList())
                }
                backups = array.map { AdminRecord.fromJson(it) }
                dbInfo = runCatching { repo.databaseInfo() as? JsonObject }.getOrNull()
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun endpointText(key: String): String {
        val obj = dbInfo?.get(key) as? JsonObject ?: return "-"
        val host = obj["host"]?.jsonPrimitive?.contentOrNull.orEmpty()
        val port = obj["port"]?.jsonPrimitive?.contentOrNull.orEmpty()
        val name = obj["name"]?.jsonPrimitive?.contentOrNull.orEmpty()
        return listOf(host, port).filter { it.isNotBlank() }.joinToString(":") +
            (if (name.isBlank()) "" else " / $name")
    }

    fun backupCount(): Int =
        (dbInfo?.get("backup_count") as? JsonPrimitive)?.intOrNull ?: 0

    fun latestBackup(): String =
        ((dbInfo?.get("latest_backup") as? JsonObject)?.get("name") as? JsonPrimitive)
            ?.contentOrNull.orEmpty()

    fun canSwitch(): Boolean =
        (dbInfo?.get("can_switch") as? JsonPrimitive)?.booleanOrNull == true

    fun testDatabase(target: String) {
        if (testingTarget != null) return
        testingTarget = target
        message = null
        viewModelScope.launch {
            try {
                val result = repo.databaseTest(target) as? JsonObject
                message = if ((result?.get("ok") as? JsonPrimitive)?.booleanOrNull == true) {
                    val host = result?.get("host")?.jsonPrimitive?.contentOrNull.orEmpty()
                    val port = result?.get("port")?.jsonPrimitive?.contentOrNull.orEmpty()
                    "连接正常：$host:$port"
                } else {
                    result?.get("detail")?.jsonPrimitive?.contentOrNull ?: "连接失败"
                }
            } catch (e: Exception) {
                message = e.message ?: "连接失败"
            } finally {
                testingTarget = null
            }
        }
    }

    fun switchDatabase(target: String, rootPassword: String, force: Boolean) {
        if (switching) return
        switching = true
        message = null
        viewModelScope.launch {
            try {
                val result = repo.databaseSwitch(target, rootPassword, force) as? JsonObject
                message = result?.get("message")?.jsonPrimitive?.contentOrNull ?: "数据库已切换"
                load()
            } catch (e: Exception) {
                message = e.message ?: "切换失败"
            } finally {
                switching = false
            }
        }
    }

    fun create() {
        if (busy) return
        busy = true
        viewModelScope.launch {
            try {
                repo.createBackup()
                message = "备份已创建"
                load()
            } catch (e: Exception) {
                error = e.message ?: "创建失败"
            } finally {
                busy = false
            }
        }
    }

    fun delete(record: AdminRecord) {
        if (busy) return
        busy = true
        viewModelScope.launch {
            try {
                repo.deleteBackup(record.string("name"))
                message = "备份已删除"
                load()
            } catch (e: Exception) {
                error = e.message ?: "删除失败"
            } finally {
                busy = false
            }
        }
    }

    fun restore(record: AdminRecord) {
        if (busy) return
        busy = true
        message = "正在恢复…"
        viewModelScope.launch {
            try {
                val response = repo.restoreBackup(record.string("name")) as? JsonObject
                val jobId = response?.get("job_id")?.jsonPrimitive?.contentOrNull
                if (jobId == null) {
                    message = "恢复任务已提交"
                } else {
                    repeat(90) {
                        delay(2000)
                        val status = repo.restoreStatus(jobId) as? JsonObject
                        val state = status?.get("status")?.jsonPrimitive?.contentOrNull ?: ""
                        val detail = status?.get("detail")?.jsonPrimitive?.contentOrNull
                        if (state == "success" || state == "completed") {
                            message = detail ?: "恢复完成"
                            return@launch
                        }
                        if (state == "failed" || state == "error") {
                            error = detail ?: "恢复失败"
                            return@launch
                        }
                    }
                    message = "恢复仍在进行，请稍后刷新"
                }
            } catch (e: Exception) {
                error = e.message ?: "恢复失败"
            } finally {
                busy = false
            }
        }
    }

    fun clearMessage() {
        message = null
    }
}

@Composable
fun BackupScreen(onBack: () -> Unit, viewModel: BackupViewModel = hiltViewModel()) {
    var pendingRestore by remember { mutableStateOf<AdminRecord?>(null) }
    var pendingDelete by remember { mutableStateOf<AdminRecord?>(null) }
    var showSwitch by remember { mutableStateOf(false) }
    var switchTarget by remember { mutableStateOf("standby") }
    var rootPassword by remember { mutableStateOf("") }
    var forceSwitch by remember { mutableStateOf(false) }
    PageScaffold(
        title = "数据库管理",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.create() }, enabled = !viewModel.busy) { Text("新建备份") }
        },
    ) { padding ->
        when {
            viewModel.loading -> LoadingView()
            viewModel.error != null && viewModel.backups.isEmpty() -> ErrorView(viewModel.error!!) { viewModel.load() }
            else -> Column(Modifier.padding(padding).fillMaxSize()) {
                viewModel.dbInfo?.let { info ->
                    Column(
                        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Text("数据库状态", style = IOS.Footnote, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("当前：${viewModel.endpointText("current")}", style = IOS.Subheadline)
                        Text("原主库：${viewModel.endpointText("primary")}", style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("NAS/备用：${viewModel.endpointText("standby")}", style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text("备份 ${viewModel.backupCount()} 个 · 最近 ${viewModel.latestBackup().ifBlank { "-" }}", style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            listOf("current" to "当前", "nas" to "NAS", "primary" to "原主库").forEach { (target, label) ->
                                TextButton(
                                    onClick = { viewModel.testDatabase(target) },
                                    enabled = viewModel.testingTarget == null,
                                ) {
                                    Text(if (viewModel.testingTarget == target) "测试中…" else "测试$label")
                                }
                            }
                        }
                        if (viewModel.canSwitch()) {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                Button(
                                    onClick = {
                                        switchTarget = "standby"
                                        rootPassword = ""
                                        forceSwitch = false
                                        showSwitch = true
                                    },
                                    enabled = !viewModel.switching,
                                ) { Text("切换到 NAS") }
                                Button(
                                    onClick = {
                                        switchTarget = "primary"
                                        rootPassword = ""
                                        forceSwitch = false
                                        showSwitch = true
                                    },
                                    enabled = !viewModel.switching,
                                ) { Text("切回原主库") }
                            }
                        }
                    }
                    HorizontalDivider()
                }
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(16.dp)) }
                if (viewModel.backups.isEmpty()) {
                    EmptyView("暂无备份")
                } else {
                    LazyColumn(Modifier.weight(1f)) {
                        items(viewModel.backups, key = { it.id }) { record ->
                            ListItem(
                                headlineContent = { Text(record.string("name")) },
                                supportingContent = { Text(record.string("created")) },
                                trailingContent = {
                                    Row {
                                        IconButton(onClick = { pendingRestore = record }) {
                                            Icon(Icons.Filled.Restore, contentDescription = "恢复")
                                        }
                                        IconButton(onClick = { pendingDelete = record }) {
                                            Icon(Icons.Filled.Delete, contentDescription = "删除")
                                        }
                                    }
                                },
                            )
                            HorizontalDivider()
                        }
                    }
                }
            }
        }
    }
    pendingRestore?.let { record ->
        AlertDialog(
            onDismissRequest = { pendingRestore = null },
            title = { Text("恢复备份") },
            text = { Text("确定用「${record.string("name")}」恢复数据库吗？") },
            confirmButton = {
                TextButton(onClick = {
                    viewModel.restore(record)
                    pendingRestore = null
                }) { Text("恢复") }
            },
            dismissButton = { TextButton(onClick = { pendingRestore = null }) { Text("取消") } },
        )
    }
    pendingDelete?.let { record ->
        AlertDialog(
            onDismissRequest = { pendingDelete = null },
            title = { Text("删除备份") },
            text = { Text("确定删除「${record.string("name")}」吗？") },
            confirmButton = {
                TextButton(onClick = {
                    viewModel.delete(record)
                    pendingDelete = null
                }) { Text("删除") }
            },
            dismissButton = { TextButton(onClick = { pendingDelete = null }) { Text("取消") } },
        )
    }
    if (showSwitch) {
        AlertDialog(
            onDismissRequest = { if (!viewModel.switching) showSwitch = false },
            title = { Text(if (switchTarget == "primary") "切回原主库 201" else "切换到 NAS 备用库") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text(
                        if (switchTarget == "primary") {
                            "切换后请恢复最近备份，补齐 NAS 上产生的新数据。"
                        } else {
                            "会把 NAS 从库提升为可写主库，请确认原主库已停止写入。"
                        },
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    OutlinedTextField(
                        value = rootPassword,
                        onValueChange = { rootPassword = it },
                        label = { Text("NAS MySQL root 密码") },
                        singleLine = true,
                        visualTransformation = PasswordVisualTransformation(),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    if (switchTarget != "primary") {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Switch(checked = forceSwitch, onCheckedChange = { forceSwitch = it })
                            Text("强制切换（已恢复备份但未配置复制时）", style = IOS.Caption)
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        viewModel.switchDatabase(switchTarget, rootPassword, forceSwitch)
                        showSwitch = false
                    },
                    enabled = rootPassword.isNotBlank() && !viewModel.switching,
                ) { Text("确认切换") }
            },
            dismissButton = {
                TextButton(onClick = { showSwitch = false }, enabled = !viewModel.switching) { Text("取消") }
            },
        )
    }
    viewModel.message?.let { text ->
        AlertDialog(
            onDismissRequest = { viewModel.clearMessage() },
            title = { Text("数据库管理") },
            text = { Text(text) },
            confirmButton = { TextButton(onClick = { viewModel.clearMessage() }) { Text("好") } },
        )
    }
}

@HiltViewModel
class UserPermissionViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val repo: ConoRepository,
) : ViewModel() {
    private val userId: String = savedStateHandle["userId"] ?: ""
    var roles by mutableStateOf<List<OptionItem>>(emptyList())
    var roleKey by mutableStateOf("")
    var menuCustomize by mutableStateOf(false)
    var menuGroups by mutableStateOf<List<PermissionGroup>>(emptyList())
    var permissionGroups by mutableStateOf<List<PermissionGroup>>(emptyList())
    var selectedMenus by mutableStateOf<Set<String>>(emptySet())
    var extra by mutableStateOf<Set<String>>(emptySet())
    var denied by mutableStateOf<Set<String>>(emptySet())
    var loading by mutableStateOf(true)
        private set
    var saving by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var saved by mutableStateOf(false)
        private set

    init {
        load()
    }

    private fun load() {
        viewModelScope.launch {
            try {
                val json = repo.userPermission(userId) as? JsonObject
                val user = json?.get("user") as? JsonObject
                roleKey = user?.get("role")?.jsonPrimitive?.contentOrNull ?: ""
                roles = (json?.get("roles") as? JsonArray)?.mapNotNull { item ->
                    val obj = item as? JsonObject ?: return@mapNotNull null
                    val key = obj["key"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                    val name = obj["name"]?.jsonPrimitive?.contentOrNull ?: key
                    OptionItem(key, "$name（$key）")
                } ?: emptyList()
                if (roleKey.isBlank()) roleKey = roles.firstOrNull()?.id ?: ""
                permissionGroups = parseGroups(json?.get("permission_groups"), "label")
                menuGroups = parseGroups(json?.get("menu_groups"), "title")
                extra = stringSet(json?.get("extra_permissions"))
                denied = stringSet(json?.get("denied_permissions"))
                selectedMenus = stringSet(json?.get("menus"))
                menuCustomize = json?.get("menu_customize")?.jsonPrimitive?.booleanOrNull ?: false
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun permissionState(code: String): Int = when {
        denied.contains(code) -> 0
        extra.contains(code) -> 1
        else -> 2
    }

    fun setPermissionState(code: String, state: Int) {
        extra = if (state == 1) extra + code else extra - code
        denied = if (state == 0) denied + code else denied - code
    }

    fun toggleMenu(title: String, selected: Boolean) {
        selectedMenus = if (selected) selectedMenus + title else selectedMenus - title
    }

    fun save() {
        if (saving) return
        saving = true
        error = null
        viewModelScope.launch {
            try {
                repo.saveUserPermission(userId, buildJsonObject {
                    put("role", roleKey)
                    put("extra_permissions", buildJsonArray { extra.sorted().forEach { add(JsonPrimitive(it)) } })
                    put("denied_permissions", buildJsonArray { denied.sorted().forEach { add(JsonPrimitive(it)) } })
                    put("menus", buildJsonArray { selectedMenus.sorted().forEach { add(JsonPrimitive(it)) } })
                    put("menu_customize", menuCustomize)
                })
                saved = true
            } catch (e: Exception) {
                error = e.message ?: "保存失败"
            } finally {
                saving = false
            }
        }
    }
}

@Composable
fun UserPermissionScreen(onBack: () -> Unit, viewModel: UserPermissionViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onBack()
    }
    PageScaffold(
        title = "用户权限",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.save() }, enabled = !viewModel.saving && !viewModel.loading) {
                if (viewModel.saving) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("保存")
            }
        },
    ) { padding ->
        if (viewModel.loading) {
            LoadingView()
        } else {
            Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                SimpleDropdown("角色", viewModel.roleKey, viewModel.roles, onSelect = { viewModel.roleKey = it })
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text("自定义菜单", modifier = Modifier.weight(1f))
                    Switch(checked = viewModel.menuCustomize, onCheckedChange = { viewModel.menuCustomize = it })
                }
                if (viewModel.menuGroups.isNotEmpty()) {
                    Text("菜单权限", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    viewModel.menuGroups.forEach { group ->
                        Text(group.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        group.items.forEach { item ->
                            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                Checkbox(
                                    checked = viewModel.selectedMenus.contains(item.code),
                                    onCheckedChange = { viewModel.toggleMenu(item.code, it) },
                                )
                                Text(item.label)
                            }
                        }
                    }
                }
                if (viewModel.permissionGroups.isNotEmpty()) {
                    Text("权限项", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    viewModel.permissionGroups.forEach { group ->
                        Text(group.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        group.items.forEach { item ->
                            PermissionStateRow(
                                label = item.label,
                                state = viewModel.permissionState(item.code),
                                onState = { viewModel.setPermissionState(item.code, it) },
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PermissionStateRow(label: String, state: Int, onState: (Int) -> Unit) {
    Column(Modifier.fillMaxWidth()) {
        Text(label, style = MaterialTheme.typography.bodyMedium)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("禁止", "允许", "继承").forEachIndexed { index, text ->
                FilterChip(
                    selected = state == index,
                    onClick = { onState(index) },
                    label = { Text(text) },
                )
            }
        }
    }
}

@HiltViewModel
class RolePermissionViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val repo: ConoRepository,
) : ViewModel() {
    private val roleId: String = savedStateHandle["roleId"] ?: ""
    private val roleKey: String = savedStateHandle["roleKey"] ?: ""
    var name by mutableStateOf("")
    var menuGroups by mutableStateOf<List<PermissionGroup>>(emptyList())
    var permissionGroups by mutableStateOf<List<PermissionGroup>>(emptyList())
    var selectedMenus by mutableStateOf<Set<String>>(emptySet())
    var selectedPermissions by mutableStateOf<Set<String>>(emptySet())
    var menuURLs by mutableStateOf<Map<String, String>>(emptyMap())
    var loading by mutableStateOf(true)
        private set
    var saving by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var saved by mutableStateOf(false)
        private set

    init {
        load()
    }

    private fun load() {
        viewModelScope.launch {
            try {
                name = roleKey
                val options = repo.rolePermissionOptions() as? JsonObject
                permissionGroups = parseGroups(options?.get("permission_groups"), "label")
                menuGroups = parseGroups(options?.get("menu_groups"), "title")
                menuURLs = menuGroups.flatMap { it.items }
                    .mapNotNull { item -> item.url?.let { (item.title ?: item.code) to it } }
                    .toMap()
                val role = repo.role(roleId) as? JsonObject
                name = role?.get("name")?.jsonPrimitive?.contentOrNull ?: roleKey
                selectedPermissions = stringSet(role?.get("permissions"))
                selectedMenus = (role?.get("menus") as? JsonArray)?.mapNotNull {
                    (it as? JsonObject)?.get("title")?.jsonPrimitive?.contentOrNull
                }?.toSet() ?: emptySet()
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun toggleMenu(title: String, selected: Boolean) {
        selectedMenus = if (selected) selectedMenus + title else selectedMenus - title
    }

    fun togglePermission(code: String, selected: Boolean) {
        selectedPermissions = if (selected) selectedPermissions + code else selectedPermissions - code
    }

    fun save() {
        if (saving) return
        saving = true
        error = null
        viewModelScope.launch {
            try {
                if (roleKey == "admin") {
                    repo.saveRole(roleId, buildJsonObject { put("name", name) })
                } else {
                    repo.saveRole(roleId, buildJsonObject {
                        put("key", roleKey)
                        put("name", name)
                        put("menus", buildJsonArray {
                            selectedMenus.sorted().forEach { title ->
                                add(buildJsonObject {
                                    put("title", title)
                                    put("url", menuURLs[title] ?: "")
                                })
                            }
                        })
                        put("permissions", buildJsonArray { selectedPermissions.sorted().forEach { add(JsonPrimitive(it)) } })
                    })
                }
                saved = true
            } catch (e: Exception) {
                error = e.message ?: "保存失败"
            } finally {
                saving = false
            }
        }
    }
}

@Composable
fun RolePermissionScreen(onBack: () -> Unit, viewModel: RolePermissionViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onBack()
    }
    PageScaffold(
        title = "角色权限",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.save() }, enabled = !viewModel.saving && !viewModel.loading) {
                if (viewModel.saving) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("保存")
            }
        },
    ) { padding ->
        if (viewModel.loading) {
            LoadingView()
        } else {
            Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                OutlinedTextField(
                    value = viewModel.name,
                    onValueChange = { viewModel.name = it },
                    label = { Text("角色名称") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                if (viewModel.menuGroups.isNotEmpty()) {
                    Text("菜单权限", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    viewModel.menuGroups.forEach { group ->
                        Text(group.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        group.items.forEach { item ->
                            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                Checkbox(
                                    checked = viewModel.selectedMenus.contains(item.code),
                                    onCheckedChange = { viewModel.toggleMenu(item.code, it) },
                                )
                                Text(item.label)
                            }
                        }
                    }
                }
                if (viewModel.permissionGroups.isNotEmpty()) {
                    Text("权限项", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    viewModel.permissionGroups.forEach { group ->
                        Text(group.name, style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        group.items.forEach { item ->
                            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                Checkbox(
                                    checked = viewModel.selectedPermissions.contains(item.code),
                                    onCheckedChange = { viewModel.togglePermission(item.code, it) },
                                )
                                Text(item.label)
                            }
                        }
                    }
                }
            }
        }
    }
}

@HiltViewModel
class AccountsViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var data by mutableStateOf<JsonObject?>(null)
        private set
    var keyword by mutableStateOf("")
        private set
    var loading by mutableStateOf(true)
        private set
    var error by mutableStateOf<String?>(null)
        private set

    init {
        load()
    }

    fun onKeywordChange(value: String) {
        keyword = value
    }

    fun load() {
        loading = true
        error = null
        viewModelScope.launch {
            try {
                data = repo.accounts(keyword) as? JsonObject
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun intValue(key: String): Int = (data?.get(key) as? JsonPrimitive)?.intOrNull ?: 0

    fun money(key: String): String =
        "¥" + String.format("%,.2f", (data?.get(key) as? JsonPrimitive)?.doubleOrNull ?: 0.0)

    fun records(key: String): List<JsonObject> =
        (data?.get(key) as? JsonArray)?.mapNotNull { it as? JsonObject } ?: emptyList()
}

@Composable
fun AccountsScreen(onBack: () -> Unit, viewModel: AccountsViewModel = hiltViewModel()) {
    var selectedTab by remember { mutableStateOf(0) }
    PageScaffold(title = "应收应付", onBack = onBack) { padding ->
        if (viewModel.loading) {
            LoadingView()
        } else {
            Column(Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
                OutlinedTextField(
                    value = viewModel.keyword,
                    onValueChange = { viewModel.onKeywordChange(it) },
                    label = { Text("搜索客户名称") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                TextButton(onClick = { viewModel.load() }, modifier = Modifier.fillMaxWidth()) { Text("查询") }
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                TabRow(selectedTabIndex = selectedTab) {
                    Tab(
                        selected = selectedTab == 0,
                        onClick = { selectedTab = 0 },
                        text = { Text("开票未付款 ${viewModel.intValue("invoiced_unpaid_count")} 单") },
                    )
                    Tab(
                        selected = selectedTab == 1,
                        onClick = { selectedTab = 1 },
                        text = { Text("未开票未付款 ${viewModel.intValue("uninvoiced_unpaid_count")} 单") },
                    )
                }
                if (selectedTab == 0) {
                    StatTile("开票应收", viewModel.money("total_invoiced_outstanding"), Modifier.fillMaxWidth())
                    AccountsSection("开票未付款合同", viewModel.records("invoiced_unpaid"))
                } else {
                    StatTile("未开票应收", viewModel.money("total_uninvoiced_outstanding"), Modifier.fillMaxWidth())
                    AccountsSection("未开票未付款合同", viewModel.records("uninvoiced_unpaid"))
                }
            }
        }
    }
}

@Composable
private fun StatTile(title: String, value: String, modifier: Modifier = Modifier) {
    androidx.compose.material3.Card(modifier = modifier) {
        Column(Modifier.padding(12.dp)) {
            Text(title, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        }
    }
}

@Composable
private fun AccountsSection(title: String, records: List<JsonObject>) {
    Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 16.dp, bottom = 6.dp))
    if (records.isEmpty()) {
        Text("暂无数据", color = MaterialTheme.colorScheme.onSurfaceVariant)
    } else {
        records.forEach { item ->
            val number = item["contract_number"]?.jsonPrimitive?.contentOrNull ?: "-"
            val customer = item["customer_name"]?.jsonPrimitive?.contentOrNull ?: ""
            val amount = item["amount"]?.jsonPrimitive?.doubleOrNull
            ListItem(
                headlineContent = { Text(number) },
                supportingContent = {
                    Text(
                        listOfNotNull(
                            customer.takeIf { it.isNotBlank() },
                            amount?.let { "¥" + String.format("%,.2f", it) },
                        ).joinToString("  ")
                    )
                },
            )
            HorizontalDivider()
        }
    }
}
