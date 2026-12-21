package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Flag
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Inventory2
import androidx.compose.material.icons.filled.ListAlt
import androidx.compose.material.icons.filled.RadioButtonUnchecked
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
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
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                item {
                    ProjectProgressSummary(viewModel.records)
                }
                items(viewModel.records, key = { it.id }) { item ->
                    ProjectProgressCard(item) { selected = item }
                }
                item {
                    Text(
                        "共 ${viewModel.records.size} 个项目",
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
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
private fun ProjectProgressSummary(records: List<ProjectProgressItem>) {
    val average = if (records.isEmpty()) 0 else records.sumOf { it.progressPercent } / records.size
    val overdue = records.count { it.isOverdue }
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        ProjectProgressMetric(
            value = "${records.size}",
            label = "项目",
            icon = Icons.Filled.Folder,
            tint = IOS.Blue,
            modifier = Modifier.weight(1f),
        )
        ProjectProgressMetric(
            value = "$average%",
            label = "平均进度",
            icon = Icons.Filled.ListAlt,
            tint = IOS.Teal,
            modifier = Modifier.weight(1f),
        )
        ProjectProgressMetric(
            value = "$overdue",
            label = "逾期",
            icon = Icons.Filled.Warning,
            tint = if (overdue > 0) IOS.Red else IOS.Green,
            modifier = Modifier.weight(1f),
        )
    }
}

@Composable
private fun ProjectProgressMetric(
    value: String,
    label: String,
    icon: ImageVector,
    tint: Color,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier
            .clip(RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface)
            .border(
                1.dp,
                MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f),
                RoundedCornerShape(14.dp),
            )
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(14.dp))
        Text(value, style = IOS.Headline, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(label, style = IOS.Caption2, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
    }
}

@Composable
private fun ProjectProgressCard(item: ProjectProgressItem, onClick: () -> Unit) {
    val color = projectStatusColor(item.progressStatus)
    Column(
        Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(IOS.Corner))
            .background(MaterialTheme.colorScheme.surface)
            .border(
                1.dp,
                MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f),
                RoundedCornerShape(IOS.Corner),
            )
            .clickable(onClick = onClick),
    ) {
        Box(Modifier.fillMaxWidth().height(3.dp).background(color.copy(alpha = 0.85f)))
        Column(
            Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(verticalAlignment = Alignment.Top) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(item.projectNumber, style = IOS.Headline, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(
                        item.customerName.ifBlank { "-" },
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                StatusBadge(item.progressStatusDisplay, color)
            }

            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                ProjectProgressChip(Icons.Filled.Inventory2, "${item.productCount} 个产品")
                if (item.currentPhaseDisplay.isNotBlank()) {
                    ProjectProgressChip(Icons.Filled.Flag, item.currentPhaseDisplay)
                }
            }

            Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("完成度", style = IOS.Caption2, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.weight(1f))
                    Text(
                        "${item.progressPercent}%",
                        style = IOS.Caption.copy(fontWeight = FontWeight.SemiBold),
                        color = color,
                    )
                }
                LinearProgressIndicator(
                    progress = { item.progressPercent.coerceIn(0, 100) / 100f },
                    modifier = Modifier.fillMaxWidth().height(6.dp).clip(CircleShape),
                    color = color,
                    trackColor = color.copy(alpha = 0.12f),
                )
            }

            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Icon(
                    Icons.Filled.CalendarMonth,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(12.dp),
                )
                Text(
                    if (item.deliveryDate.isBlank()) "未设置交期" else "交期 ${item.deliveryDate}",
                    style = IOS.Caption2,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.weight(1f))
                val days = item.daysToDelivery
                val badge = when {
                    item.isOverdue -> "已逾期" to IOS.Red
                    days == null -> "未设置" to IOS.Gray
                    days < 0 -> "已逾期 ${-days} 天" to IOS.Red
                    days < 7 -> "剩 $days 天" to IOS.Orange
                    else -> "剩 $days 天" to IOS.Gray
                }
                StatusBadge(badge.first, badge.second)
            }

            if (item.missingItems.isNotEmpty()) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    Icon(Icons.Filled.Warning, contentDescription = null, tint = IOS.Orange, modifier = Modifier.size(12.dp))
                    Text(
                        "缺 ${item.missingItems.size} 项资料",
                        style = IOS.Caption2.copy(fontWeight = FontWeight.SemiBold),
                        color = IOS.Orange,
                    )
                    Text(
                        item.missingItems.take(2).joinToString("、"),
                        style = IOS.Caption2,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }

            if (item.phases.isNotEmpty()) {
                ProjectPhaseStrip(item.phases)
            }
        }
    }
}

@Composable
private fun ProjectProgressChip(icon: ImageVector, text: String) {
    Row(
        Modifier.clip(CircleShape)
            .background(MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f))
            .padding(horizontal = 7.dp, vertical = 4.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(10.dp))
        Text(
            text,
            style = IOS.Caption2,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun ProjectPhaseStrip(phases: List<ProjectProgressPhase>) {
    Row(
        Modifier.horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        phases.forEach { phase ->
            val tint = if (phase.done) IOS.Green else IOS.Blue
            Row(
                Modifier.clip(CircleShape)
                    .background(tint.copy(alpha = 0.08f))
                    .padding(horizontal = 7.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(4.dp),
            ) {
                Box(Modifier.size(5.dp).clip(CircleShape).background(tint.copy(alpha = if (phase.done) 1f else 0.45f)))
                Text(
                    phase.label,
                    style = IOS.Caption2,
                    color = if (phase.done) IOS.Green else MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                )
            }
        }
    }
}

@Composable
private fun ProjectProgressDetailDialog(item: ProjectProgressItem, onDismiss: () -> Unit) {
    val color = projectStatusColor(item.progressStatus)
    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(item.projectNumber, style = IOS.Headline, maxLines = 1)
                    Text(
                        item.customerName.ifBlank { "-" },
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                    )
                }
                StatusBadge(item.progressStatusDisplay, color)
            }
        },
        text = {
            Column(
                Modifier.heightIn(max = 520.dp).verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                Column(
                    Modifier.fillMaxWidth()
                        .clip(RoundedCornerShape(14.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f))
                        .padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            "${item.progressPercent}%",
                            style = IOS.LargeTitle.copy(fontSize = 30.sp),
                            color = color,
                        )
                        Spacer(Modifier.width(10.dp))
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(
                                item.currentPhaseDisplay.ifBlank { item.progressStatusDisplay },
                                style = IOS.SubheadlineSemibold,
                            )
                            Text(
                                "当前阶段",
                                style = IOS.Caption2,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                    LinearProgressIndicator(
                        progress = { item.progressPercent.coerceIn(0, 100) / 100f },
                        modifier = Modifier.fillMaxWidth().height(7.dp).clip(CircleShape),
                        color = color,
                        trackColor = color.copy(alpha = 0.12f),
                    )
                }

                InfoRow("交期", item.deliveryDate)
                InfoRow("产品数", "${item.productCount}")
                InfoRow(
                    "距交期",
                    when {
                        item.isOverdue -> "已逾期"
                        item.daysToDelivery == null -> "-"
                        item.daysToDelivery!! >= 0 -> "剩 ${item.daysToDelivery} 天"
                        else -> "已逾期 ${-item.daysToDelivery!!} 天"
                    },
                )

                if (item.missingItems.isNotEmpty()) {
                    Text("缺资料", style = IOS.Footnote, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    item.missingItems.forEach { missing ->
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            Icon(Icons.Filled.Warning, contentDescription = null, tint = IOS.Orange, modifier = Modifier.size(12.dp))
                            Text(missing, style = IOS.Subheadline, color = IOS.Orange)
                        }
                    }
                } else {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Filled.CheckCircle, contentDescription = null, tint = IOS.Green, modifier = Modifier.size(13.dp))
                        Text("资料齐全", style = IOS.Subheadline, color = IOS.Green)
                    }
                }

                Text("阶段进度", style = IOS.Footnote, color = MaterialTheme.colorScheme.onSurfaceVariant)
                item.phases.forEachIndexed { index, phase ->
                    ProjectPhaseTimelineRow(
                        phase = phase,
                        isLast = index == item.phases.lastIndex,
                    )
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("关闭") } },
    )
}

@Composable
private fun ProjectPhaseTimelineRow(phase: ProjectProgressPhase, isLast: Boolean) {
    val tint = if (phase.done) IOS.Green else IOS.Blue
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.size(10.dp).clip(CircleShape).background(tint))
            if (!isLast) {
                Box(Modifier.width(1.dp).height(30.dp).background(MaterialTheme.colorScheme.outlineVariant))
            }
        }
        Column(Modifier.weight(1f).padding(bottom = if (isLast) 0.dp else 6.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(phase.label, style = IOS.SubheadlineSemibold, modifier = Modifier.weight(1f))
                StatusBadge(if (phase.done) "已完成" else "进行中", tint)
            }
            if (phase.stages.isEmpty()) {
                Text(
                    "产品级节点，请查看项目进度列表",
                    style = IOS.Caption2,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            } else {
                phase.stages.forEach { stage ->
                    Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        Icon(
                            if (stage.done) Icons.Filled.CheckCircle else Icons.Filled.RadioButtonUnchecked,
                            contentDescription = null,
                            tint = if (stage.done) IOS.Green else IOS.Gray,
                            modifier = Modifier.size(12.dp).padding(top = 1.dp),
                        )
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(1.dp)) {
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
