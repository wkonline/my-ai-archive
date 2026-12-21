package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ListAlt
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.ConoRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull

data class ProjectProgressStage(
    val code: String,
    val label: String,
    val status: String,
    val done: Boolean,
    val date: String,
    val note: String,
)

data class ProjectProgressPhase(
    val key: String,
    val label: String,
    val status: String,
    val done: Boolean,
    val stages: List<ProjectProgressStage>,
)

data class ProjectProgressItem(
    val id: String,
    val projectNumber: String,
    val customerName: String,
    val productCount: Int,
    val progressPercent: Int,
    val progressStatus: String,
    val progressStatusDisplay: String,
    val currentPhaseDisplay: String,
    val deliveryDate: String,
    val isOverdue: Boolean,
    val daysToDelivery: Int?,
    val missingItems: List<String>,
    val phases: List<ProjectProgressPhase>,
)

@HiltViewModel
class ProjectProgressViewModel @Inject constructor(
    private val repo: ConoRepository,
) : ViewModel() {
    var records by mutableStateOf<List<ProjectProgressItem>>(emptyList())
        private set
    var loading by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set

    fun load() {
        if (loading) return
        loading = true
        error = null
        viewModelScope.launch {
            try {
                records = parseProjectProgress(repo.projectProgress())
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }
}

@Composable
fun ProjectProgressScreen(
    inline: Boolean = false,
    viewModel: ProjectProgressViewModel = hiltViewModel(),
) {
    var selected by remember { mutableStateOf<ProjectProgressItem?>(null) }
    LaunchedEffect(Unit) {
        if (viewModel.records.isEmpty()) viewModel.load()
    }

    Column(Modifier.fillMaxSize().background(pageGradientBrush())) {
        if (!inline) LargeTitle("项目进度")
        when {
            viewModel.loading && viewModel.records.isEmpty() -> LoadingView("加载项目进度…")
            viewModel.error != null && viewModel.records.isEmpty() ->
                ErrorView(viewModel.error!!) { viewModel.load() }
            viewModel.records.isEmpty() -> EmptyStateView(
                icon = Icons.Filled.ListAlt,
                title = "暂无项目进度",
                message = "当前年度还没有未发货项目",
            )
            else -> LazyColumn(
                Modifier.fillMaxSize(),
                contentPadding = androidx.compose.foundation.layout.PaddingValues(
                    horizontal = 16.dp, vertical = 10.dp,
                ),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(viewModel.records, key = { it.id }) { item ->
                    ProjectProgressCard(item) { selected = item }
                }
                item {
                    Text(
                        "共 ${viewModel.records.size} 个项目",
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp),
                    )
                }
            }
        }
    }

    selected?.let { item ->
        ProjectProgressDetailDialog(item) { selected = null }
    }
}

@Composable
private fun ProjectProgressCard(item: ProjectProgressItem, onClick: () -> Unit) {
    val color = projectStatusColor(item.progressStatus)
    Column(
        Modifier.fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface, RoundedCornerShape(IOS.Corner))
            .border(
                1.dp,
                MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f),
                RoundedCornerShape(IOS.Corner),
            )
            .clickable(onClick = onClick)
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                item.projectNumber,
                style = IOS.Headline,
                modifier = Modifier.weight(1f),
            )
            StatusBadge(item.progressStatusDisplay, color)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                item.customerName.ifBlank { "-" },
                style = IOS.Subheadline,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.weight(1f),
            )
            Text("${item.productCount} 个产品", style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            LinearProgressIndicator(
                progress = { item.progressPercent.coerceIn(0, 100) / 100f },
                modifier = Modifier.weight(1f).height(6.dp),
                color = color,
                trackColor = color.copy(alpha = 0.12f),
            )
            Text(
                "${item.progressPercent}%",
                style = IOS.Caption.copy(fontWeight = FontWeight.SemiBold),
                color = color,
                modifier = Modifier.width(42.dp),
            )
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                if (item.deliveryDate.isBlank()) "未设置交期" else "交期 ${item.deliveryDate}",
                style = IOS.Caption,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.weight(1f),
            )
            val days = item.daysToDelivery
            when {
                item.isOverdue -> Text("已逾期", style = IOS.Caption2, color = IOS.Red)
                days != null -> Text(
                    if (days >= 0) "剩 $days 天" else "已逾期 ${-days} 天",
                    style = IOS.Caption2,
                    color = if (days < 7) IOS.Orange else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (item.missingItems.isNotEmpty()) {
            Text(
                "缺：${item.missingItems.joinToString("、")}",
                style = IOS.Caption2,
                color = IOS.Orange,
            )
        }
    }
}

@Composable
private fun ProjectProgressDetailDialog(item: ProjectProgressItem, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(item.projectNumber) },
        text = {
            Column(
                Modifier.heightIn(max = 480.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                InfoRow("客户", item.customerName)
                InfoRow("当前阶段", item.currentPhaseDisplay.ifBlank { item.progressStatusDisplay })
                InfoRow("完成度", "${item.progressPercent}%")
                InfoRow("交期", item.deliveryDate)
                InfoRow("产品数", "${item.productCount}")
                if (item.missingItems.isNotEmpty()) {
                    Text("缺资料", style = IOS.Footnote, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(item.missingItems.joinToString("、"), style = IOS.Subheadline, color = IOS.Orange)
                }
                Text("阶段", style = IOS.Footnote, color = MaterialTheme.colorScheme.onSurfaceVariant)
                item.phases.forEach { phase ->
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(phase.label, style = IOS.SubheadlineSemibold, modifier = Modifier.weight(1f))
                            StatusBadge(
                                if (phase.done) "已完成" else "进行中",
                                if (phase.done) IOS.Green else IOS.Blue,
                            )
                        }
                        if (phase.stages.isEmpty()) {
                            Text(
                                "产品级节点，请查看项目进度列表",
                                style = IOS.Caption2,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        } else {
                            phase.stages.forEach { stage ->
                                Row(verticalAlignment = Alignment.Top) {
                                    Text(
                                        if (stage.done) "✓" else "○",
                                        style = IOS.Caption,
                                        color = if (stage.done) IOS.Green else IOS.Gray,
                                        modifier = Modifier.width(18.dp),
                                    )
                                    Column(Modifier.weight(1f)) {
                                        Text(stage.label, style = IOS.Caption)
                                        if (stage.note.isNotBlank()) {
                                            Text(
                                                stage.note,
                                                style = IOS.Caption2,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            )
                                        }
                                    }
                                    if (stage.date.isNotBlank()) {
                                        Text(
                                            stage.date.take(10),
                                            style = IOS.Caption2,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("关闭") } },
    )
}

private fun projectStatusColor(status: String): Color = when (status) {
    "completed" -> IOS.Green
    "blocked" -> IOS.Red
    "shipping" -> IOS.Orange
    "packaging" -> IOS.Purple
    "production" -> IOS.Blue
    "purchase" -> IOS.Teal
    "preparation" -> IOS.Indigo
    else -> IOS.Gray
}

private fun JsonObject.str(key: String): String =
    (this[key] as? JsonPrimitive)?.contentOrNull.orEmpty()

private fun JsonObject.int(key: String): Int =
    (this[key] as? JsonPrimitive)?.intOrNull ?: 0

private fun JsonObject.bool(key: String): Boolean =
    (this[key] as? JsonPrimitive)?.booleanOrNull ?: false

private fun JsonObject.arr(key: String): JsonArray? = this[key] as? JsonArray

private fun parseProjectProgress(root: JsonElement): List<ProjectProgressItem> {
    val obj = root as? JsonObject ?: return emptyList()
    val results = obj.arr("results") ?: return emptyList()
    return results.mapNotNull { element ->
        val item = element as? JsonObject ?: return@mapNotNull null
        val phases = item.arr("phases")?.mapNotNull phaseLoop@ { phaseElement ->
            val phase = phaseElement as? JsonObject ?: return@phaseLoop null
            val stages = phase.arr("stages")?.mapNotNull stageLoop@ { stageElement ->
                val stage = stageElement as? JsonObject ?: return@stageLoop null
                ProjectProgressStage(
                    code = stage.str("code"),
                    label = stage.str("label"),
                    status = stage.str("status"),
                    done = stage.bool("done"),
                    date = stage.str("date"),
                    note = stage.str("note"),
                )
            }.orEmpty()
            ProjectProgressPhase(
                key = phase.str("key"),
                label = phase.str("label"),
                status = phase.str("status"),
                done = phase.bool("done"),
                stages = stages,
            )
        }.orEmpty()
        val missing = item.arr("missing_items")?.mapNotNull {
            (it as? JsonPrimitive)?.contentOrNull
        }.orEmpty()
        ProjectProgressItem(
            id = item.str("id").ifBlank { item.str("project_number") },
            projectNumber = item.str("project_number"),
            customerName = item.str("customer_name"),
            productCount = item.int("product_count"),
            progressPercent = item.int("progress_percent"),
            progressStatus = item.str("progress_status"),
            progressStatusDisplay = item.str("progress_status_display"),
            currentPhaseDisplay = item.str("current_phase_display"),
            deliveryDate = item.str("delivery_date"),
            isOverdue = item.bool("is_overdue"),
            daysToDelivery = (item["days_to_delivery"] as? JsonPrimitive)?.intOrNull,
            missingItems = missing,
            phases = phases,
        )
    }
}
