package com.cono.aftersales.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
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
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.ApiException
import com.cono.aftersales.data.ConoRepository
import com.cono.aftersales.data.OptionItem
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

data class PowerSegment(
    val fieldName: String,
    val code: String,
    val display: String,
)

@HiltViewModel
class PowerModelViewModel @Inject constructor(
    private val repo: ConoRepository,
) : ViewModel() {
    var loading by mutableStateOf(true)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var message by mutableStateOf<String?>(null)
        private set
    var saving by mutableStateOf(false)
        private set

    var powerTypes by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var ratings by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var topologies by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var controlModes by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var regulationModes by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var industries by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var attachments by mutableStateOf<List<OptionItem>>(emptyList())
        private set
    var outputUnit by mutableStateOf("")
        private set
    var versionNo by mutableStateOf("")
        private set

    var powerType by mutableStateOf("")
    var multiCount by mutableStateOf("1")
    var rating by mutableStateOf("")
    var topology by mutableStateOf("")
    var controlMode by mutableStateOf("")
    var outputValue by mutableStateOf("")
    var regulationMode by mutableStateOf("")
    var industry by mutableStateOf("")
    var attachment by mutableStateOf("")
    var remark by mutableStateOf("")

    var previewCode by mutableStateOf("")
        private set
    var previewSegments by mutableStateOf<List<PowerSegment>>(emptyList())
        private set
    var previewErrors by mutableStateOf<List<String>>(emptyList())
        private set

    var history by mutableStateOf<List<JsonObject>>(emptyList())
        private set
    var historyLoading by mutableStateOf(false)
        private set

    init {
        load()
    }

    fun load() {
        loading = true
        error = null
        viewModelScope.launch {
            try {
                val root = repo.powerModelBootstrap() as? JsonObject
                    ?: error("选型配置格式不正确")
                powerTypes = parseOptions(root["power_types"])
                ratings = parseOptions(root["ratings"])
                topologies = parseOptions(root["topologies"])
                controlModes = parseOptions(root["control_modes"])
                regulationModes = parseOptions(root["regulation_modes"])
                industries = parseOptions(root["industries"])
                outputUnit = parseOptions(root["output_parameters"]).firstOrNull()?.label?.substringAfter(" ", "") ?: ""
                versionNo = (root["version"] as? JsonObject)
                    ?.get("version_no")?.jsonPrimitive?.contentOrNull.orEmpty()
                powerType = powerType.ifBlank { powerTypes.firstOrNull()?.id.orEmpty() }
                topology = topology.ifBlank { topologies.firstOrNull()?.id.orEmpty() }
                controlMode = controlMode.ifBlank { controlModes.firstOrNull()?.id.orEmpty() }
                regulationMode = regulationMode.ifBlank { regulationModes.firstOrNull()?.id.orEmpty() }
                industry = industry.ifBlank { industries.firstOrNull()?.id.orEmpty() }
                if (powerTypes.isEmpty() || industries.isEmpty()) {
                    error = "电源型号基础配置不完整，请联系管理员检查规则配置。"
                } else if (industry.isNotBlank()) {
                    loadAttachments()
                }
            } catch (e: Exception) {
                error = e.message ?: "加载选型配置失败"
            } finally {
                loading = false
            }
        }
    }

    fun onIndustryChange(value: String) {
        industry = value
        attachment = ""
        attachments = emptyList()
        loadAttachments()
    }

    private fun loadAttachments() {
        if (industry.isBlank()) return
        viewModelScope.launch {
            try {
                val root = repo.powerModelAttachments(industry)
                val array = when (root) {
                    is JsonArray -> root
                    is JsonObject -> root["results"] as? JsonArray ?: JsonArray(emptyList())
                    else -> JsonArray(emptyList())
                }
                attachments = array.mapNotNull { element ->
                    val obj = element as? JsonObject ?: return@mapNotNull null
                    val code = obj["code"]?.jsonPrimitive?.contentOrNull.orEmpty()
                    if (code.isBlank()) return@mapNotNull null
                    OptionItem(code, "${obj["code"]?.jsonPrimitive?.contentOrNull.orEmpty()} ${obj["name"]?.jsonPrimitive?.contentOrNull.orEmpty()}")
                }
                attachment = attachments.firstOrNull()?.id.orEmpty()
            } catch (e: Exception) {
                message = "附件编码加载失败：${e.message ?: "未知错误"}"
            }
        }
    }

    fun preview() {
        viewModelScope.launch { fetchPreview() }
    }

    private suspend fun fetchPreview(): Boolean {
        previewErrors = emptyList()
        return try {
            val result = repo.powerModelPreview(payload()) as? JsonObject
                ?: return false
            previewCode = result["model_code"]?.jsonPrimitive?.contentOrNull.orEmpty()
            previewSegments = (result["segments"] as? JsonArray).orEmpty().mapNotNull { element ->
                val obj = element as? JsonObject ?: return@mapNotNull null
                PowerSegment(
                    fieldName = obj["field_name"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                    code = obj["code"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                    display = obj["display"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                )
            }
            versionNo = (result["rule_version"] as? JsonObject)
                ?.get("version_no")?.jsonPrimitive?.contentOrNull.orEmpty()
            if (previewCode.isBlank()) {
                previewErrors = listOf("型号参数校验未通过")
                false
            } else {
                true
            }
        } catch (e: ApiException) {
            previewCode = ""
            previewSegments = emptyList()
            previewErrors = listOf(e.message)
            false
        } catch (e: Exception) {
            previewCode = ""
            previewSegments = emptyList()
            previewErrors = listOf(e.message ?: "预览失败")
            false
        }
    }

    fun save() {
        if (saving) return
        saving = true
        message = null
        viewModelScope.launch {
            try {
                if (!fetchPreview()) return@launch
                repo.savePowerModel(payload(remark))
                message = "型号已保存：$previewCode"
            } catch (e: ApiException) {
                message = if (e.status == 409) "该型号已存在，不能重复保存" else e.message
            } catch (e: Exception) {
                message = e.message ?: "保存失败"
            } finally {
                saving = false
            }
        }
    }

    fun loadHistory() {
        if (historyLoading) return
        historyLoading = true
        viewModelScope.launch {
            try {
                val root = repo.powerModelRecords()
                val array = when (root) {
                    is JsonArray -> root
                    is JsonObject -> root["results"] as? JsonArray ?: JsonArray(emptyList())
                    else -> JsonArray(emptyList())
                }
                history = array.mapNotNull { it as? JsonObject }
            } catch (e: Exception) {
                message = e.message ?: "历史记录加载失败"
            } finally {
                historyLoading = false
            }
        }
    }

    private fun payload(remark: String? = null): JsonObject = buildJsonObject {
        put("power_type", powerType)
        put("multi_count", multiCount.toIntOrNull() ?: 1)
        put("rating", rating)
        put("topology", topology)
        put("control_mode", controlMode)
        put("output_value", outputValue)
        put("regulation_mode", regulationMode)
        put("industry", industry)
        put("attachment", attachment)
        if (remark != null) put("remark", remark)
    }

    private fun parseOptions(value: JsonElement?): List<OptionItem> {
        val array = value as? JsonArray ?: return emptyList()
        return array.mapNotNull { element ->
            val obj = element as? JsonObject ?: return@mapNotNull null
            val code = obj["code"]?.jsonPrimitive?.contentOrNull.orEmpty()
            val name = obj["name"]?.jsonPrimitive?.contentOrNull.orEmpty()
            if (code.isBlank() && name.isBlank()) return@mapNotNull null
            val id = code.ifBlank { name }
            val unit = obj["unit"]?.jsonPrimitive?.contentOrNull.orEmpty()
            OptionItem(id, if (unit.isBlank()) name else "$name $unit")
        }
    }
}

@Composable
fun PowerModelScreen(onBack: () -> Unit, viewModel: PowerModelViewModel = hiltViewModel()) {
    var showHistory by remember { mutableStateOf(false) }
    PageScaffold(
        title = "电源型号选型",
        onBack = onBack,
        actions = {
            TextButton(onClick = {
                viewModel.loadHistory()
                showHistory = true
            }) { Text("历史") }
        },
    ) { padding ->
        when {
            viewModel.loading -> LoadingView()
            viewModel.error != null -> ErrorView(viewModel.error!!) { viewModel.load() }
            else -> Column(
                Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Text("基础参数", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                SimpleDropdown("电源类型", viewModel.powerType, viewModel.powerTypes) { viewModel.powerType = it }
                OutlinedTextField(
                    value = viewModel.multiCount,
                    onValueChange = { viewModel.multiCount = it },
                    label = { Text("一拖多数量") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = viewModel.rating,
                    onValueChange = { viewModel.rating = it },
                    label = { Text("额定功率") },
                    placeholder = { Text("如 100 或 100/150") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                if (viewModel.ratings.isNotEmpty()) {
                    Text(
                        "常用：" + viewModel.ratings.take(8).joinToString("、") { it.id },
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }

                HorizontalDivider()
                Text("结构与控制", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                SimpleDropdown("拓扑结构", viewModel.topology, viewModel.topologies) { viewModel.topology = it }
                SimpleDropdown("控制方式", viewModel.controlMode, viewModel.controlModes) { viewModel.controlMode = it }
                OutlinedTextField(
                    value = viewModel.outputValue,
                    onValueChange = { viewModel.outputValue = it },
                    label = { Text(if (viewModel.outputUnit.isBlank()) "最高工作频率/最大电流" else "最高工作频率/最大电流（${viewModel.outputUnit}）") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                    modifier = Modifier.fillMaxWidth(),
                )
                SimpleDropdown("调功方式", viewModel.regulationMode, viewModel.regulationModes) { viewModel.regulationMode = it }

                HorizontalDivider()
                Text("行业附件", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                SimpleDropdown("应用行业", viewModel.industry, viewModel.industries) { viewModel.onIndustryChange(it) }
                SimpleDropdown("附件编码", viewModel.attachment, viewModel.attachments) { viewModel.attachment = it }

                HorizontalDivider()
                Text("型号预览", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                if (viewModel.previewCode.isBlank()) {
                    Text("填写参数后点击生成预览", style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
                } else {
                    Text(viewModel.previewCode, style = IOS.Headline, color = IOS.Accent)
                    if (viewModel.versionNo.isNotBlank()) {
                        Text("规则版本：${viewModel.versionNo}", style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    viewModel.previewSegments.forEach { segment ->
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                            Text(segment.fieldName, style = IOS.Caption)
                            Text(segment.code, style = IOS.Caption.copy(fontWeight = FontWeight.SemiBold))
                            Text(segment.display, style = IOS.Caption2, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                viewModel.previewErrors.forEach { Text(it, style = IOS.Caption, color = IOS.Red) }
                Button(onClick = { viewModel.preview() }, modifier = Modifier.fillMaxWidth()) {
                    Text("生成预览")
                }

                OutlinedTextField(
                    value = viewModel.remark,
                    onValueChange = { viewModel.remark = it },
                    label = { Text("备注（选填）") },
                    minLines = 2,
                    modifier = Modifier.fillMaxWidth(),
                )
                Button(
                    onClick = { viewModel.save() },
                    enabled = !viewModel.saving,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(if (viewModel.saving) "保存中…" else "保存型号记录")
                }
                viewModel.message?.let {
                    Text(it, style = IOS.Subheadline, color = if (it.contains("已保存")) IOS.Green else IOS.Red)
                }
            }
        }
    }

    if (showHistory) {
        AlertDialog(
            onDismissRequest = { showHistory = false },
            title = { Text("电源型号历史") },
            text = {
                if (viewModel.historyLoading) {
                    LoadingView("加载历史…")
                } else if (viewModel.history.isEmpty()) {
                    Text("暂无型号记录")
                } else {
                    Column(
                        Modifier.heightIn(max = 420.dp).verticalScroll(rememberScrollState()),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        viewModel.history.forEach { record ->
                            Column {
                                Text(
                                    record["model_code"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                                    style = IOS.SubheadlineSemibold,
                                )
                                Text(
                                    listOfNotNull(
                                        record["industry_code"]?.jsonPrimitive?.contentOrNull,
                                        record["created_by_name"]?.jsonPrimitive?.contentOrNull,
                                        record["created_at"]?.jsonPrimitive?.contentOrNull,
                                    ).joinToString(" · "),
                                    style = IOS.Caption,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                HorizontalDivider()
                            }
                        }
                    }
                }
            },
            confirmButton = { TextButton(onClick = { showHistory = false }) { Text("关闭") } },
        )
    }
}
