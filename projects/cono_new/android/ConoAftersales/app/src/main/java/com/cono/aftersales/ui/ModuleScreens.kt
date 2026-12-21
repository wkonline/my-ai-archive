package com.cono.aftersales.ui

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.provider.MediaStore
import androidx.compose.foundation.clickable
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.draw.clip
import androidx.compose.foundation.border
import androidx.compose.foundation.background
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
import androidx.compose.foundation.lazy.itemsIndexed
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
import androidx.compose.material.icons.filled.Person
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
import androidx.compose.material3.rememberSwipeToDismissBoxState
import androidx.compose.material3.SwipeToDismissBoxValue
import androidx.compose.material3.SwipeToDismissBox
import androidx.compose.material3.TextButton
import androidx.compose.ui.graphics.Color
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material.icons.filled.CalendarMonth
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
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.PhotoCamera
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.FileProvider
import coil.compose.AsyncImage
import kotlinx.serialization.json.intOrNull
import java.io.File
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
import com.cono.aftersales.data.ProductImageItem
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
    inline: Boolean = false,
) {
    val module = ModuleCatalog.find(moduleKey)
    when (module.customScreen) {
        "company" -> CompanyScreen(onBack)
        "systemSetting" -> SystemSettingScreen(onBack)
        "backup" -> BackupScreen(onBack)
        "accounts" -> AccountsScreen(onBack)
        "projectProgress" -> ProjectProgressScreen(inline = inline)
        "projectFiles" -> ProjectFilesScreen(onBack)
        "powerModel" -> PowerModelScreen(onBack)
        else -> GenericModuleList(module, onBack, onOpenDetail, onOpenForm, inline)
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GenericModuleList(
    module: ModuleDefinition,
    onBack: () -> Unit,
    onOpenDetail: (String) -> Unit,
    onOpenForm: (String?) -> Unit,
    inline: Boolean = false,
    viewModel: ModuleListViewModel = hiltViewModel(),
) {
    var pendingDelete by remember { mutableStateOf<AdminRecord?>(null) }
    val body: @Composable (PaddingValues) -> Unit = { padding ->
        ModuleListBody(
            module = module,
            viewModel = viewModel,
            padding = padding,
            showInlineAdd = inline,
            onOpenDetail = onOpenDetail,
            onOpenForm = onOpenForm,
            onDelete = { pendingDelete = it },
        )
    }
    if (inline) {
        body(PaddingValues(0.dp))
    } else {
        PageScaffold(
            title = module.title,
            onBack = onBack,
            actions = {
                IconButton(onClick = { viewModel.refresh() }) {
                    Icon(Icons.Filled.Refresh, contentDescription = "刷新", tint = IOS.Accent)
                }
                if (module.canCreate) {
                    IconButton(onClick = { onOpenForm(null) }) {
                        Icon(Icons.Filled.Add, contentDescription = "新增", tint = IOS.Accent)
                    }
                }
            },
            content = body,
        )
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

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ModuleListBody(
    module: ModuleDefinition,
    viewModel: ModuleListViewModel,
    padding: PaddingValues,
    showInlineAdd: Boolean,
    onOpenDetail: (String) -> Unit,
    onOpenForm: (String?) -> Unit,
    onDelete: (AdminRecord) -> Unit,
) {
    Column(Modifier.padding(padding).fillMaxSize()) {
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            IOSSearchField(
                value = viewModel.search,
                onValueChange = { viewModel.onSearchChange(it) },
                placeholder = "搜索${module.title}",
                onSubmit = { viewModel.refresh() },
                modifier = Modifier.weight(1f),
            )
            if (showInlineAdd && module.canCreate) {
                IconButton(onClick = { onOpenForm(null) }) {
                    Icon(Icons.Filled.Add, contentDescription = "新增", tint = IOS.Accent)
                }
            }
        }
        when {
            viewModel.loading && viewModel.records.isEmpty() -> LoadingView()
            viewModel.error != null && viewModel.records.isEmpty() ->
                ErrorView(viewModel.error!!) { viewModel.refresh() }
            viewModel.records.isEmpty() -> EmptyStateView(
                icon = moduleIcon(module.key),
                title = "暂无${module.title}",
                message = if (module.canCreate) "点击右上角 + 新增一条记录" else "这里还没有数据",
            )
            else -> LazyColumn(
                Modifier.weight(1f).fillMaxWidth(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
            ) {
                val lastIndex = viewModel.records.lastIndex
                itemsIndexed(viewModel.records, key = { _, record -> record.id }) { index, record ->
                    val shape = groupedRowShape(index, lastIndex)
                    val dismissState = rememberSwipeToDismissBoxState(
                        confirmValueChange = { value ->
                            if (value == SwipeToDismissBoxValue.EndToStart) {
                                onDelete(record)
                            }
                            false
                        },
                    )
                    SwipeToDismissBox(
                        state = dismissState,
                        enableDismissFromStartToEnd = false,
                        enableDismissFromEndToStart = module.canDelete,
                        backgroundContent = {
                            Box(
                                Modifier.fillMaxSize()
                                    .clip(shape)
                                    .background(IOS.Red)
                                    .padding(horizontal = 20.dp),
                                contentAlignment = Alignment.CenterEnd,
                            ) {
                                Icon(
                                    Icons.Filled.Delete,
                                    contentDescription = "删除",
                                    tint = Color.White,
                                )
                            }
                        },
                    ) {
                        ModuleRecordRow(
                            module = module,
                            record = record,
                            shape = shape,
                            showDivider = index != lastIndex,
                            onClick = { onOpenDetail(record.id) },
                        )
                    }
                }
                if (viewModel.records.size < viewModel.total) {
                    item {
                        TextButton(
                            onClick = { viewModel.loadMore() },
                            modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                        ) {
                            Text(
                                if (viewModel.loading) "加载中…"
                                else "加载更多（${viewModel.records.size}/${viewModel.total}）",
                                style = IOS.SubheadlineMedium,
                                color = IOS.Accent,
                            )
                        }
                    }
                } else {
                    item {
                        Text(
                            "共 ${viewModel.total} 条",
                            style = IOS.Caption,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = TextAlign.Center,
                            modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp),
                        )
                    }
                }
            }
        }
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
                Column(
                    Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())
                        .background(pageGradientBrush()).padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(
                            primaryText(module, record),
                            style = IOS.Headline,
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
                    SectionCard("详情", moduleIcon(module.key)) {
                        val keys = record.values.keys.filter { it != "id" && it != "is_delete" }.toList()
                        keys.forEachIndexed { index, key ->
                            val label = module.columns.firstOrNull { it.key == key }?.title ?: key
                            InfoRow(label, record.string(key))
                            if (index != keys.lastIndex) {
                                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                            }
                        }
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

    var productImages by mutableStateOf<List<ProductImageItem>>(emptyList())
        private set
    var imagesUploading by mutableStateOf(false)
        private set
    var imagesError by mutableStateOf<String?>(null)
        private set

    val serverUrl: String get() = repo.session.serverUrl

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

    fun uploadProductImage(bytes: ByteArray, fileName: String, mime: String) {
        val id = recordId ?: return
        if (imagesUploading) return
        imagesUploading = true
        imagesError = null
        viewModelScope.launch {
            try {
                repo.uploadProductImage(id, bytes, fileName, mime)
                productImages = parseImages(repo.record(module, id))
            } catch (e: Exception) {
                imagesError = e.message ?: "上传失败"
            } finally {
                imagesUploading = false
            }
        }
    }

    fun deleteProductImage(imageId: Int) {
        val id = recordId ?: return
        viewModelScope.launch {
            try {
                repo.deleteProductImage(id, imageId)
                productImages = productImages.filterNot { it.id == imageId }
            } catch (e: Exception) {
                imagesError = e.message ?: "删除失败"
            }
        }
    }

    fun reportImagesError(message: String) {
        imagesError = message
    }

    private fun parseImages(record: AdminRecord): List<ProductImageItem> {
        val imagesJson = record.values["images"] as? JsonArray ?: return emptyList()
        return imagesJson.mapNotNull { item ->
            val obj = item as? JsonObject ?: return@mapNotNull null
            val imageId = obj["id"]?.jsonPrimitive?.intOrNull ?: return@mapNotNull null
            val url = obj["url"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
            ProductImageItem(imageId, url)
        }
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
        if (module.key == "product") {
            productImages = parseImages(record)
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
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState())
                    .background(pageGradientBrush()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                SectionCard("基本信息", moduleIcon(module.key)) {
                    module.fields.forEach { field ->
                        FieldInput(field, viewModel, onPickDate = { dateField = field.key })
                    }
                }
                if (module.key == "product" && viewModel.isEditing) {
                    ProductImagesSection(viewModel)
                }
                if (module.key == "customer") {
                    SectionCard("联系人", Icons.Filled.Person) {
                        viewModel.contacts.forEachIndexed { index, contact ->
                            ContactEditor(
                                contact = contact,
                                onChange = { viewModel.updateContact(index, it) },
                                onRemove = { viewModel.removeContact(index) },
                            )
                        }
                        OutlinedButton(onClick = { viewModel.addContact() }) { Text("添加联系人") }
                    }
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

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ProductImagesSection(viewModel: ModuleFormViewModel) {
    val context = LocalContext.current
    var cameraUri by remember { mutableStateOf<Uri?>(null) }

    fun upload(uri: Uri, fileName: String, mime: String) {
        val bytes = runCatching {
            context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
        }.getOrNull()
        if (bytes == null) {
            viewModel.reportImagesError("读取图片失败")
        } else {
            viewModel.uploadProductImage(bytes, fileName, mime)
        }
    }

    val galleryLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri -> uri?.let { upload(it, "product.jpg", "image/jpeg") } }

    val cameraLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            cameraUri?.let { upload(it, "product.jpg", "image/jpeg") }
        }
    }

    SectionCard("产品图片", Icons.Filled.PhotoCamera) {
        if (viewModel.productImages.isEmpty()) {
            Text(
                "还没有产品图片",
                style = IOS.Caption,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        } else {
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                viewModel.productImages.forEach { item ->
                    Box {
                        AsyncImage(
                            model = viewModel.serverUrl.trimEnd('/') + item.url,
                            contentDescription = "产品图片",
                            contentScale = ContentScale.Crop,
                            modifier = Modifier
                                .size(92.dp)
                                .clip(RoundedCornerShape(8.dp))
                                .background(MaterialTheme.colorScheme.surfaceVariant),
                        )
                        IconButton(
                            onClick = { viewModel.deleteProductImage(item.id) },
                            modifier = Modifier
                                .align(Alignment.TopEnd)
                                .size(28.dp)
                                .background(Color.Black.copy(alpha = 0.45f), CircleShape),
                        ) {
                            Icon(
                                Icons.Filled.Close,
                                contentDescription = "删除图片",
                                tint = Color.White,
                                modifier = Modifier.size(16.dp),
                            )
                        }
                    }
                }
            }
        }
        viewModel.imagesError?.let {
            Text(it, style = IOS.Caption, color = MaterialTheme.colorScheme.error)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(
                onClick = {
                    val dir = File(context.cacheDir, "images").apply { mkdirs() }
                    val file = File.createTempFile("product_", ".jpg", dir)
                    val uri = FileProvider.getUriForFile(
                        context,
                        "${context.packageName}.fileprovider",
                        file,
                    )
                    val intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE).apply {
                        putExtra(MediaStore.EXTRA_OUTPUT, uri)
                        addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION or
                            Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    cameraUri = uri
                    cameraLauncher.launch(intent)
                },
                enabled = !viewModel.imagesUploading,
            ) {
                if (viewModel.imagesUploading) {
                    CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                } else {
                    Text("拍照")
                }
            }
            OutlinedButton(
                onClick = { galleryLauncher.launch("image/*") },
                enabled = !viewModel.imagesUploading,
            ) {
                Text("从相册选择")
            }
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
            IOSFormField(
                label = label,
                value = value,
                onValueChange = { viewModel.setValue(field.key, it) },
                singleLine = field.kind != FieldKind.Multiline,
                minLines = if (field.kind == FieldKind.Multiline) 3 else 1,
                placeholder = field.placeholder,
                visualTransformation = if (field.kind == FieldKind.Password) {
                    PasswordVisualTransformation()
                } else {
                    VisualTransformation.None
                },
                keyboardOptions = KeyboardOptions(
                    keyboardType = if (field.kind == FieldKind.Number) KeyboardType.Number else KeyboardType.Text,
                ),
            )
        }

        FieldKind.Date -> {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(label, style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Row(
                    Modifier.fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant)
                        .clickable(onClick = onPickDate)
                        .padding(horizontal = 14.dp, vertical = 14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        viewModel.dates[field.key]?.let { formatDate(it) } ?: "请选择日期",
                        style = IOS.Subheadline,
                        modifier = Modifier.weight(1f),
                    )
                    Icon(
                        Icons.Filled.CalendarMonth,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(18.dp),
                    )
                }
            }
        }

        FieldKind.Toggle -> {
            Row(
                Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(label, style = IOS.Subheadline)
                Switch(
                    checked = viewModel.flags[field.key] ?: false,
                    onCheckedChange = { viewModel.setFlag(field.key, it) },
                    colors = SwitchDefaults.colors(
                        checkedThumbColor = Color.White,
                        checkedTrackColor = IOS.Accent,
                    ),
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
