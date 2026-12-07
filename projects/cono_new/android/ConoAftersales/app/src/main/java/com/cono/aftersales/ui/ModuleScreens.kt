package com.cono.aftersales.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.AdminRecord
import com.cono.aftersales.data.ConoRepository
import com.cono.aftersales.data.FieldDefinition
import com.cono.aftersales.data.FieldKind
import com.cono.aftersales.data.ModuleDefinition
import com.cono.aftersales.data.OptionItem
import com.cono.aftersales.data.OptionSource
import com.cono.aftersales.modules.ModuleCatalog
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import javax.inject.Inject

@HiltViewModel
class ModuleListViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val repo: ConoRepository,
) : ViewModel() {
    val module: ModuleDefinition = ModuleCatalog.find(savedStateHandle["moduleKey"] ?: "")
    var records by mutableStateOf<List<AdminRecord>>(emptyList())
        private set
    var total by mutableIntStateOf(0)
        private set
    var loading by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var search by mutableStateOf("")
        private set
    private var page = 1

    init {
        refresh()
    }

    fun onSearchChange(value: String) {
        search = value
    }

    fun refresh() {
        page = 1
        load(reset = true)
    }

    fun loadMore() {
        if (records.size >= total) return
        page += 1
        load(reset = false)
    }

    private fun load(reset: Boolean) {
        if (loading) return
        loading = true
        error = null
        viewModelScope.launch {
            try {
                val result = repo.list(module, page, search)
                records = if (reset) result.records else records + result.records
                total = result.total
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun delete(record: AdminRecord) {
        viewModelScope.launch {
            try {
                repo.delete(module, record.id)
                refresh()
            } catch (e: Exception) {
                error = e.message ?: "删除失败"
            }
        }
    }
}

@Composable
fun ModuleListScreen(
    moduleKey: String,
    onBack: () -> Unit,
    onOpenDetail: (String) -> Unit,
    onOpenForm: (String?) -> Unit,
) {
    val module = ModuleCatalog.find(moduleKey)
    when (module.customScreen) {
        "company" -> CompanyScreen(onBack)
        "systemSetting" -> SystemSettingScreen(onBack)
        "backup" -> BackupScreen(onBack)
        "accounts" -> AccountsScreen(onBack)
        else -> GenericModuleList(module, onBack, onOpenDetail, onOpenForm)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GenericModuleList(
    module: ModuleDefinition,
    onBack: () -> Unit,
    onOpenDetail: (String) -> Unit,
    onOpenForm: (String?) -> Unit,
    viewModel: ModuleListViewModel = hiltViewModel(),
) {
    var pendingDelete by remember { mutableStateOf<AdminRecord?>(null) }
    PageScaffold(
        title = module.title,
        onBack = onBack,
        actions = {
            IconButton(onClick = { viewModel.refresh() }) {
                Icon(Icons.Filled.Refresh, contentDescription = "刷新")
            }
            if (module.canCreate) {
                IconButton(onClick = { onOpenForm(null) }) {
                    Icon(Icons.Filled.Add, contentDescription = "新增")
                }
            }
        },
    ) { padding ->
        Column(Modifier.padding(padding).fillMaxSize()) {
            OutlinedTextField(
                value = viewModel.search,
                onValueChange = { viewModel.onSearchChange(it) },
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                placeholder = { Text("搜索${module.title}") },
                leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                singleLine = true,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { viewModel.refresh() }),
            )
            when {
                viewModel.loading && viewModel.records.isEmpty() -> LoadingView()
                viewModel.error != null && viewModel.records.isEmpty() -> ErrorView(viewModel.error!!) { viewModel.refresh() }
                viewModel.records.isEmpty() -> EmptyView("暂无${module.title}")
                else -> LazyColumn(Modifier.weight(1f)) {
                    items(viewModel.records, key = { it.id }) { record ->
                        ListItem(
                            headlineContent = { Text(primaryText(module, record)) },
                            supportingContent = { Text(subtitleText(module, record), maxLines = 2) },
                            leadingContent = { Icon(Icons.Filled.ChevronRight, contentDescription = null) },
                            trailingContent = {
                                if (module.canDelete) {
                                    IconButton(onClick = { pendingDelete = record }) {
                                        Icon(Icons.Filled.DeleteOutline, contentDescription = "删除")
                                    }
                                }
                            },
                            modifier = Modifier.clickable { onOpenDetail(record.id) },
                        )
                        HorizontalDivider()
                    }
                    if (viewModel.records.size < viewModel.total) {
                        item {
                            TextButton(
                                onClick = { viewModel.loadMore() },
                                modifier = Modifier.fillMaxWidth().padding(12.dp),
                            ) {
                                Text(
                                    if (viewModel.loading) "加载中…"
                                    else "加载更多（${viewModel.records.size}/${viewModel.total}）"
                                )
                            }
                        }
                    }
                }
            }
        }
    }
    pendingDelete?.let { record ->
        AlertDialog(
            onDismissRequest = { pendingDelete = null },
            title = { Text("删除${module.title}") },
            text = { Text("确定删除「${primaryText(module, record)}」吗？") },
            confirmButton = {
                TextButton(onClick = {
                    viewModel.delete(record)
                    pendingDelete = null
                }) { Text("删除") }
            },
            dismissButton = { TextButton(onClick = { pendingDelete = null }) { Text("取消") } },
        )
    }
}

@HiltViewModel
class ModuleDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val repo: ConoRepository,
) : ViewModel() {
    val module: ModuleDefinition = ModuleCatalog.find(savedStateHandle["moduleKey"] ?: "")
    val recordId: String = savedStateHandle["recordId"] ?: ""
    var record by mutableStateOf<AdminRecord?>(null)
        private set
    var loading by mutableStateOf(true)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var resetResult by mutableStateOf<String?>(null)
        private set
    var busy by mutableStateOf(false)
        private set

    init {
        load()
    }

    fun load() {
        loading = true
        error = null
        viewModelScope.launch {
            try {
                record = repo.record(module, recordId)
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun delete(onDone: () -> Unit) {
        if (busy) return
        busy = true
        viewModelScope.launch {
            try {
                repo.delete(module, recordId)
                onDone()
            } catch (e: Exception) {
                error = e.message ?: "删除失败"
            } finally {
                busy = false
            }
        }
    }

    fun resetUserPassword() {
        if (busy) return
        busy = true
        viewModelScope.launch {
            try {
                val json = repo.resetPassword(recordId)
                resetResult = (json as? JsonObject)?.get("password")?.jsonPrimitive?.contentOrNull ?: "已重置"
            } catch (e: Exception) {
                error = e.message ?: "重置失败"
            } finally {
                busy = false
            }
        }
    }

    fun clearResetResult() {
        resetResult = null
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ModuleDetailScreen(
    onBack: () -> Unit,
    onEdit: (String) -> Unit,
    onDeleted: () -> Unit,
    onOpenUserPermission: (String) -> Unit,
    onOpenRolePermission: (String, String) -> Unit,
    viewModel: ModuleDetailViewModel = hiltViewModel(),
) {
    val module = viewModel.module
    var confirmDelete by remember { mutableStateOf(false) }
    PageScaffold(
        title = module.title,
        onBack = onBack,
        actions = {
            if (module.canEdit) {
                IconButton(onClick = { onEdit(viewModel.recordId) }) {
                    Icon(Icons.Filled.Edit, contentDescription = "编辑")
                }
            }
            if (module.canDelete) {
                IconButton(onClick = { confirmDelete = true }) {
                    Icon(Icons.Filled.Delete, contentDescription = "删除")
                }
            }
        },
    ) { padding ->
        when {
            viewModel.loading -> LoadingView()
            viewModel.error != null && viewModel.record == null -> ErrorView(viewModel.error!!) { viewModel.load() }
            viewModel.record == null -> EmptyView("记录不存在")
            else -> {
                val record = viewModel.record!!
                LazyColumn(
                    Modifier.padding(padding).fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    item {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(
                                primaryText(module, record),
                                style = MaterialTheme.typography.headlineSmall,
                                fontWeight = FontWeight.SemiBold,
                            )
                            if (module.key == "user") {
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    OutlinedButton(
                                        onClick = { viewModel.resetUserPassword() },
                                        enabled = !viewModel.busy,
                                    ) { Text("重置密码") }
                                    OutlinedButton(onClick = { onOpenUserPermission(viewModel.recordId) }) {
                                        Text("权限配置")
                                    }
                                }
                            }
                            if (module.key == "role") {
                                OutlinedButton(
                                    onClick = { onOpenRolePermission(viewModel.recordId, record.string("key")) },
                                ) { Text("权限配置") }
                            }
                        }
                    }
                    items(record.values.keys.filter { it != "id" && it != "is_delete" }.toList()) { key ->
                        val label = module.columns.firstOrNull { it.key == key }?.title ?: key
                        ListItem(
                            headlineContent = {
                                Text(
                                    label,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            },
                            supportingContent = {
                                Text(record.string(key).ifBlank { "-" }, style = MaterialTheme.typography.bodyLarge)
                            },
                        )
                        HorizontalDivider()
                    }
                }
            }
        }
    }
    if (confirmDelete) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("删除${module.title}") },
            text = { Text("确定删除这条记录吗？") },
            confirmButton = {
                TextButton(onClick = {
                    confirmDelete = false
                    viewModel.delete(onDeleted)
                }) { Text("删除") }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("取消") } },
        )
    }
    viewModel.resetResult?.let { password ->
        AlertDialog(
            onDismissRequest = { viewModel.clearResetResult() },
            title = { Text("密码已重置") },
            text = { Text("新密码：$password") },
            confirmButton = { TextButton(onClick = { viewModel.clearResetResult() }) { Text("好") } },
        )
    }
}

data class ContactDraft(
    val serverId: String? = null,
    val name: String = "",
    val phone: String = "",
    val title: String = "",
    val remark: String = "",
    val isPrimary: Boolean = false,
)

@HiltViewModel
class ModuleFormViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val repo: ConoRepository,
) : ViewModel() {
    val module: ModuleDefinition = ModuleCatalog.find(savedStateHandle["moduleKey"] ?: "")
    val recordId: String? = savedStateHandle.get<String>("recordId")
    val isEditing: Boolean get() = !recordId.isNullOrBlank()

    var values by mutableStateOf<Map<String, String>>(emptyMap())
        private set
    var dates by mutableStateOf<Map<String, Long>>(emptyMap())
        private set
    var flags by mutableStateOf<Map<String, Boolean>>(emptyMap())
        private set
    var options by mutableStateOf<Map<OptionSource, List<OptionItem>>>(emptyMap())
        private set
    var contacts by mutableStateOf<List<ContactDraft>>(emptyList())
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
        loadOptions()
        load()
    }

    fun setValue(key: String, value: String) {
        values = values + (key to value)
    }

    fun setDate(key: String, millis: Long) {
        dates = dates + (key to millis)
    }

    fun setFlag(key: String, value: Boolean) {
        flags = flags + (key to value)
    }

    fun addContact() {
        contacts = contacts + ContactDraft(isPrimary = contacts.isEmpty())
    }

    fun updateContact(index: Int, contact: ContactDraft) {
        contacts = contacts.toMutableList().also { it[index] = contact }
    }

    fun removeContact(index: Int) {
        contacts = contacts.toMutableList().also { it.removeAt(index) }
    }

    private fun loadOptions() {
        val sources = module.fields
            .map { it.optionSource }
            .filter { it != OptionSource.Static }
            .distinct()
        viewModelScope.launch {
            val loaded = mutableMapOf<OptionSource, List<OptionItem>>()
            sources.forEach { source ->
                runCatching { repo.options(source) }.onSuccess { loaded[source] = it }
            }
            options = loaded
        }
    }

    private fun load() {
        viewModelScope.launch {
            try {
                if (isEditing) {
                    val record = repo.record(module, recordId!!)
                    applyRecord(record)
                } else {
                    applyDefaults()
                }
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    private fun applyRecord(record: AdminRecord) {
        val newValues = mutableMapOf<String, String>()
        val newDates = mutableMapOf<String, Long>()
        val newFlags = mutableMapOf<String, Boolean>()
        module.fields.forEach { field ->
            when (field.kind) {
                FieldKind.Toggle -> newFlags[field.key] =
                    record.values[field.key]?.jsonPrimitive?.booleanOrNull ?: false
                FieldKind.Date -> parseDate(record.string(field.key))?.let { newDates[field.key] = it }
                else -> newValues[field.key] = record.string(field.key)
            }
        }
        values = newValues
        dates = newDates
        flags = newFlags
        if (module.key == "customer") {
            val contactsJson = record.values["contacts"] as? JsonArray
            contacts = contactsJson?.mapNotNull { item ->
                val obj = item as? JsonObject ?: return@mapNotNull null
                ContactDraft(
                    serverId = obj["id"]?.jsonPrimitive?.contentOrNull,
                    name = obj["name"]?.jsonPrimitive?.contentOrNull ?: "",
                    phone = obj["phone"]?.jsonPrimitive?.contentOrNull ?: "",
                    title = obj["title"]?.jsonPrimitive?.contentOrNull ?: "",
                    remark = obj["remark"]?.jsonPrimitive?.contentOrNull ?: "",
                    isPrimary = obj["is_primary"]?.jsonPrimitive?.booleanOrNull ?: false,
                )
            } ?: emptyList()
        }
    }

    private fun applyDefaults() {
        val newValues = mutableMapOf<String, String>()
        val newDates = mutableMapOf<String, Long>()
        val newFlags = mutableMapOf<String, Boolean>()
        module.fields.forEach { field ->
            when (field.kind) {
                FieldKind.Toggle -> newFlags[field.key] = field.key == "is_active"
                FieldKind.Date -> newDates[field.key] = System.currentTimeMillis()
                else -> newValues[field.key] = ""
            }
        }
        if (module.key == "user") newValues["gender"] = "1"
        if (module.key == "announcement") newValues["kind"] = "1"
        values = newValues
        dates = newDates
        flags = newFlags
    }

    fun save() {
        if (saving) return
        error = null
        for (field in module.fields) {
            if (!field.required) continue
            when (field.kind) {
                FieldKind.Toggle -> Unit
                FieldKind.Date -> if (dates[field.key] == null) {
                    error = "请选择${field.label}"
                    return
                }
                else -> {
                    if (field.key == "password" && isEditing) continue
                    if (values[field.key].isNullOrBlank()) {
                        error = "请填写${field.label}"
                        return
                    }
                }
            }
        }
        if (module.key == "user" && !isEditing && values["password"].isNullOrBlank()) {
            error = "请填写初始密码"
            return
        }

        val intSources = setOf(
            OptionSource.Users, OptionSource.Departments, OptionSource.Categories,
            OptionSource.Warehouses, OptionSource.Customers, OptionSource.Products,
            OptionSource.Contracts, OptionSource.Services, OptionSource.Plans,
        )
        val payload = buildJsonObject {
            module.fields.forEach { field ->
                val raw = values[field.key] ?: ""
                when (field.kind) {
                    FieldKind.Toggle -> put(field.key, flags[field.key] ?: false)
                    FieldKind.Date -> dates[field.key]?.let { put(field.key, formatDate(it)) }
                    FieldKind.Number -> {
                        if (raw.isNotBlank()) {
                            raw.toIntOrNull()?.let { put(field.key, it) }
                                ?: raw.toDoubleOrNull()?.let { put(field.key, it) }
                        }
                    }
                    FieldKind.Picker -> {
                        if (raw.isNotBlank()) {
                            if (field.optionSource in intSources || field.key == "gender" || field.key == "kind") {
                                raw.toIntOrNull()?.let { put(field.key, it) } ?: put(field.key, raw)
                            } else {
                                put(field.key, raw)
                            }
                        }
                    }
                    FieldKind.Password -> {
                        if (!(field.key == "password" && isEditing && raw.isBlank())) {
                            put(field.key, raw)
                        }
                    }
                    FieldKind.Text, FieldKind.Multiline -> put(field.key, raw)
                }
            }
            if (module.key == "customer") {
                put("contacts", buildJsonArray {
                    contacts.forEach { contact ->
                        add(buildJsonObject {
                            contact.serverId?.let { id ->
                                val number = id.toIntOrNull()
                                if (number != null) put("id", number) else put("id", id)
                            }
                            put("name", contact.name)
                            put("phone", contact.phone)
                            put("title", contact.title)
                            put("remark", contact.remark)
                            put("is_primary", contact.isPrimary)
                        })
                    }
                })
            }
        }

        saving = true
        viewModelScope.launch {
            try {
                if (isEditing) {
                    repo.update(module, recordId!!, payload)
                } else {
                    repo.create(module, payload)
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

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ModuleFormScreen(
    onBack: () -> Unit,
    onSaved: () -> Unit,
    viewModel: ModuleFormViewModel = hiltViewModel(),
) {
    val module = viewModel.module
    var dateField by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onSaved()
    }
    PageScaffold(
        title = if (viewModel.isEditing) "编辑${module.title}" else "新增${module.title}",
        onBack = onBack,
        actions = {
            TextButton(
                onClick = { viewModel.save() },
                enabled = !viewModel.saving && !viewModel.loading,
            ) {
                if (viewModel.saving) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                } else {
                    Text("保存")
                }
            }
        },
    ) { padding ->
        when {
            viewModel.loading -> LoadingView()
            else -> Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                module.fields.forEach { field ->
                    FieldInput(field, viewModel, onPickDate = { dateField = field.key })
                }
                if (module.key == "customer") {
                    Text("联系人", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    viewModel.contacts.forEachIndexed { index, contact ->
                        ContactEditor(
                            contact = contact,
                            onChange = { viewModel.updateContact(index, it) },
                            onRemove = { viewModel.removeContact(index) },
                        )
                    }
                    OutlinedButton(onClick = { viewModel.addContact() }) { Text("添加联系人") }
                }
                Spacer(Modifier.height(24.dp))
            }
        }
    }
    dateField?.let { key ->
        val state = rememberDatePickerState(
            initialSelectedDateMillis = viewModel.dates[key] ?: System.currentTimeMillis(),
        )
        DatePickerDialog(
            onDismissRequest = { dateField = null },
            confirmButton = {
                TextButton(onClick = {
                    state.selectedDateMillis?.let { viewModel.setDate(key, it) }
                    dateField = null
                }) { Text("确定") }
            },
            dismissButton = { TextButton(onClick = { dateField = null }) { Text("取消") } },
        ) {
            DatePicker(state = state)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun FieldInput(
    field: FieldDefinition,
    viewModel: ModuleFormViewModel,
    onPickDate: () -> Unit,
) {
    val value = viewModel.values[field.key] ?: ""
    val label = field.label + if (field.required) " *" else ""
    when (field.kind) {
        FieldKind.Text, FieldKind.Number, FieldKind.Password, FieldKind.Multiline -> {
            OutlinedTextField(
                value = value,
                onValueChange = { viewModel.setValue(field.key, it) },
                label = { Text(label) },
                placeholder = if (field.placeholder != null) {
                    { Text(field.placeholder) }
                } else {
                    null
                },
                singleLine = field.kind != FieldKind.Multiline,
                minLines = if (field.kind == FieldKind.Multiline) 3 else 1,
                keyboardOptions = KeyboardOptions(
                    keyboardType = if (field.kind == FieldKind.Number) KeyboardType.Number else KeyboardType.Text,
                ),
                visualTransformation = if (field.kind == FieldKind.Password) {
                    PasswordVisualTransformation()
                } else {
                    VisualTransformation.None
                },
                modifier = Modifier.fillMaxWidth(),
            )
        }

        FieldKind.Date -> {
            OutlinedButton(onClick = onPickDate, modifier = Modifier.fillMaxWidth()) {
                Text(viewModel.dates[field.key]?.let { formatDate(it) } ?: label)
            }
        }

        FieldKind.Toggle -> {
            Row(
                Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(label, style = MaterialTheme.typography.bodyLarge)
                Switch(
                    checked = viewModel.flags[field.key] ?: false,
                    onCheckedChange = { viewModel.setFlag(field.key, it) },
                )
            }
        }

        FieldKind.Picker -> {
            var expanded by remember { mutableStateOf(false) }
            val options = viewModel.options[field.optionSource] ?: field.options
            val selected = options.firstOrNull { it.id == value }
            ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
                OutlinedTextField(
                    value = selected?.label ?: "",
                    onValueChange = {},
                    readOnly = true,
                    label = { Text(label) },
                    trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
                    modifier = Modifier
                        .menuAnchor(MenuAnchorType.PrimaryNotEditable)
                        .fillMaxWidth(),
                )
                ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
                    options.forEach { option ->
                        DropdownMenuItem(
                            text = { Text(option.label) },
                            onClick = {
                                viewModel.setValue(field.key, option.id)
                                expanded = false
                            },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ContactEditor(
    contact: ContactDraft,
    onChange: (ContactDraft) -> Unit,
    onRemove: () -> Unit,
) {
    Card(shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("联系人", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                IconButton(onClick = onRemove) {
                    Icon(Icons.Filled.DeleteOutline, contentDescription = "删除")
                }
            }
            OutlinedTextField(
                value = contact.name,
                onValueChange = { onChange(contact.copy(name = it)) },
                label = { Text("姓名") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = contact.phone,
                onValueChange = { onChange(contact.copy(phone = it)) },
                label = { Text("电话") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = contact.title,
                onValueChange = { onChange(contact.copy(title = it)) },
                label = { Text("职务") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = contact.remark,
                onValueChange = { onChange(contact.copy(remark = it)) },
                label = { Text("备注") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("主联系人", modifier = Modifier.weight(1f))
                Switch(
                    checked = contact.isPrimary,
                    onCheckedChange = { onChange(contact.copy(isPrimary = it)) },
                )
            }
        }
    }
}

private val dateFormat = SimpleDateFormat("yyyy-MM-dd", Locale.CHINA)

fun formatDate(millis: Long): String = dateFormat.format(Date(millis))

fun parseDate(raw: String): Long? = runCatching { dateFormat.parse(raw)?.time }.getOrNull()
