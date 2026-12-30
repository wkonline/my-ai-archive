package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.cono.aftersales.data.AdminRecord
import com.cono.aftersales.data.ModuleDefinition
import java.util.Locale

fun groupedRowShape(index: Int, lastIndex: Int): Shape = when {
    index == 0 && index == lastIndex -> RoundedCornerShape(14.dp)
    index == 0 -> RoundedCornerShape(topStart = 14.dp, topEnd = 14.dp)
    index == lastIndex -> RoundedCornerShape(bottomStart = 14.dp, bottomEnd = 14.dp)
    else -> RectangleShape
}

@Composable
fun ModuleRecordRow(
    module: ModuleDefinition,
    record: AdminRecord,
    shape: Shape,
    showDivider: Boolean,
    onClick: () -> Unit,
) {
    when (module.key) {
        "contract" -> ContractRow(record, shape, showDivider, onClick)
        "contractProduct" -> ContractProductRow(record, shape, showDivider, onClick)
        "collection" -> CollectionRow(record, shape, showDivider, onClick)
        "invoice" -> InvoiceRow(record, shape, showDivider, onClick)
        "plan" -> PlanRow(record, shape, showDivider, onClick)
        "task" -> TaskRow(record, shape, showDivider, onClick)
        "delivery" -> DeliveryRow(record, shape, showDivider, onClick)
        "service" -> ServiceRow(record, shape, showDivider, onClick)
        "servicedetail" -> ServiceDetailRow(record, shape, showDivider, onClick)
        "returnProduct" -> ReturnProductRow(record, shape, showDivider, onClick)
        "flowArchive" -> FlowArchiveRow(record, shape, showDivider, onClick)
        "flowOut" -> FlowOutRow(record, shape, showDivider, onClick)
        "flowReturn" -> FlowReturnRow(record, shape, showDivider, onClick)
        "contractFile" -> ContractFileRow(record, shape, showDivider, onClick)
        "productLabel" -> ProductLabelRow(record, shape, showDivider, onClick)
        "log" -> LogRow(record, shape, showDivider, onClick)
        else -> AdminRecordRow(module, record, shape, showDivider, onClick)
    }
}

@Composable
private fun RecordRowShell(
    shape: Shape,
    showDivider: Boolean,
    dividerInset: Dp,
    onClick: () -> Unit,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        Modifier.fillMaxWidth()
            .clip(shape)
            .background(MaterialTheme.colorScheme.surface)
            .clickable(onClick = onClick),
    ) {
        Column(
            Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(7.dp),
            content = content,
        )
        if (showDivider) {
            HorizontalDivider(
                Modifier.padding(start = dividerInset),
                color = MaterialTheme.colorScheme.outlineVariant,
            )
        }
    }
}

@Composable
private fun AdminRecordRow(
    module: ModuleDefinition,
    record: AdminRecord,
    shape: Shape,
    showDivider: Boolean,
    onClick: () -> Unit,
) {
    RecordRowShell(shape, showDivider, 66.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(38.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(moduleTint(module.key).copy(alpha = 0.13f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    moduleIcon(module.key),
                    contentDescription = null,
                    tint = moduleTint(module.key),
                    modifier = Modifier.size(16.dp),
                )
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    primaryText(module, record),
                    style = IOS.SubheadlineSemibold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                val subtitle = adminSubtitle(module, record)
                if (subtitle.isNotBlank()) {
                    Text(
                        subtitle,
                        style = IOS.Caption,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            Icon(
                Icons.Filled.ChevronRight,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.55f),
                modifier = Modifier.size(14.dp),
            )
        }
    }
}

@Composable
private fun ContractRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val paymentRatio = record.int("payment_ratio").coerceIn(0, 100)
    val invoiceRatio = record.int("invoice_ratio").coerceIn(0, 100)
    val outstanding = record.double("outstanding_balance")
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("contract_number"), Modifier.weight(1f))
            Amount(money(record.double("total_price")))
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Meta(
                record.textOf("customer_name").ifBlank { "-" },
                Modifier.weight(1f),
                color = MaterialTheme.colorScheme.onSurface,
                style = IOS.Subheadline,
            )
            Meta(record.textOf("date"))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            ProgressBlock(
                "回款 $paymentRatio%",
                paymentRatio,
                if (record.boolOf("payment_completed")) IOS.Green else IOS.Blue,
                Modifier.weight(1f),
            )
            ProgressBlock(
                "开票 $invoiceRatio%",
                invoiceRatio,
                if (record.boolOf("invoice_completed")) IOS.Green else IOS.Orange,
                Modifier.weight(1f),
            )
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            val saler = record.textOf("saler_name")
            Meta(
                if (saler.isBlank()) "" else "业务经理：$saler",
                Modifier.weight(1f),
                style = IOS.Caption2,
            )
            Text(
                "尾款 ${money(outstanding)}",
                style = IOS.Caption2,
                color = if (outstanding > 0) IOS.Red else IOS.Green,
            )
        }
    }
}

@Composable
private fun ContractProductRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("contract_number"), Modifier.weight(1f))
            Amount(money(record.double("total_price")))
        }
        Meta(
            record.textOf("customer_name"),
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
        )
        Meta(joinNonBlank(" · ", record.textOf("category_name"), record.textOf("product_model")))
        Meta(
            "数量 ${record.int("quantity")} ${record.textOf("unit")} × ${money(record.double("price"))}",
            style = IOS.Caption2,
        )
    }
}

@Composable
private fun CollectionRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val total = record.double("contract_total_price")
    val balance = record.double("contract_balance")
    val ratio = record.int("collection_ratio").coerceIn(0, 100)
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("customer_name").ifBlank { "-" }, Modifier.weight(1f))
            Amount(money(record.double("amount")), IOS.Green)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Meta(
                record.textOf("contract_number"),
                Modifier.weight(1f),
                color = IOS.Blue,
                style = IOS.Subheadline,
            )
            Meta(record.textOf("date"))
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Meta(
                record.textOf("collection_method_display"),
                Modifier.weight(1f, fill = false),
                style = IOS.Caption2,
            )
            if (total > 0) {
                Meta("合同 ${money(total, decimals = false)}", Modifier.weight(1f, fill = false), style = IOS.Caption2)
            }
            if (balance != 0.0) {
                Text(
                    "欠款 ${money(balance, decimals = false)}",
                    style = IOS.Caption2,
                    color = if (balance > 0) IOS.Red else IOS.Green,
                    maxLines = 1,
                )
            }
        }
        if (ratio > 0) {
            ProgressBlock("回款进度", ratio, if (ratio >= 100) IOS.Green else IOS.Blue)
        }
    }
}

@Composable
private fun InvoiceRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("customer_name").ifBlank { "-" }, Modifier.weight(1f))
            Amount(money(record.double("amount")), IOS.Orange)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Meta(
                record.textOf("contract_number"),
                Modifier.weight(1f),
                color = IOS.Blue,
                style = IOS.Subheadline,
            )
            Meta(record.textOf("date"))
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Meta(
                "发票号：${record.textOf("invoice_number").ifBlank { "-" }}",
                Modifier.weight(1f),
                style = IOS.Caption2,
            )
            Meta(record.textOf("invoice_man_name"), style = IOS.Caption2)
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            Meta("剩余未开发票", Modifier.weight(1f), style = IOS.Caption2)
            Meta(
                money(record.double("contract_uninvoiced_amount")),
                style = IOS.Caption2,
                color = if (record.double("contract_uninvoiced_amount") > 0) IOS.Orange else IOS.Green,
            )
        }
    }
}

@Composable
private fun PlanRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val status = record.textOf("completed_status_display").ifBlank { record.statusText() }
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("plan_number").ifBlank { "备用计划" }, Modifier.weight(1f))
            if (status.isNotBlank()) StatusBadge(status, statusColor(status))
        }
        Meta(
            record.textOf("customer_name"),
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
        )
        Meta(joinNonBlank(" · ", record.textOf("productcategory_name"), record.textOf("product_model")))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Meta(
                "数量 ${record.int("quantity")}${record.textOf("unit_display")}",
                style = IOS.Caption2,
            )
            Meta("已派 ${record.int("tasked_quantity")}", style = IOS.Caption2)
            Meta("已发 ${record.int("delivered_quantity")}", style = IOS.Caption2)
        }
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Meta(labeled("生效", record.textOf("effective_date")), style = IOS.Caption2)
            Meta(labeled("交货", record.textOf("delivery_date")), style = IOS.Caption2)
        }
    }
}

@Composable
private fun TaskRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val status = record.statusText()
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("task_number"), Modifier.weight(1f))
            if (status.isNotBlank()) StatusBadge(status, statusColor(status))
        }
        Meta(
            record.textOf("title"),
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Meta(
                labeled("负责人", record.textOf("production_man_name", "assignee_name")),
                Modifier.weight(1f),
            )
            Meta(record.textOf("plan_number"))
        }
        Meta(
            labeled("截止", record.textOf("deadline")).ifBlank {
                labeled("日期", record.textOf("date"))
            },
            style = IOS.Caption2,
        )
    }
}

@Composable
private fun DeliveryRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("customer_name").ifBlank { "-" }, Modifier.weight(1f))
            Meta(record.textOf("date"))
        }
        Meta(record.textOf("contract_number"))
        val product = joinNonBlank(" · ", record.textOf("productcategory", "productcategory_name"), record.textOf("product"))
        Meta("$product × ${record.int("quantity")}")
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Meta(labeled("收货人", record.textOf("contact_person")), style = IOS.Caption2)
            Meta(labeled("发货人", record.textOf("delivery_man_name")), style = IOS.Caption2)
        }
    }
}

@Composable
private fun ServiceRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("service_number"), Modifier.weight(1f))
            Meta(record.textOf("date"))
        }
        Meta(
            record.textOf("customer_name").ifBlank { "未知客户" },
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
        )
        Meta(
            joinNonBlank(
                " · ",
                record.textOf("productcategory_name"),
                record.textOf("product_model"),
                record.textOf("product_number"),
            ),
        )
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            val warranty = record.textOf("warranty_display").ifBlank { "质保" }
            StatusBadge(warranty, if (record.int("warranty") == 2) IOS.Green else IOS.Orange)
            val warrantyEnd = record.textOf("warranty_end_display").ifBlank { "状态" }
            StatusBadge(warrantyEnd, if (record.int("warranty_end") == 2) IOS.Green else IOS.Orange)
            val returnStatus = record.textOf("return_status_display").ifBlank { "返件" }
            StatusBadge(returnStatus, if (record.int("return_status") == 2) IOS.Blue else IOS.Gray)
            Spacer(Modifier.weight(1f))
            Meta(record.textOf("repairman_name"), style = IOS.Caption2)
        }
    }
}

@Composable
private fun ServiceDetailRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("service_number"), Modifier.weight(1f))
            Meta(record.textOf("repair_date", "date"))
        }
        Meta(
            record.textOf("customer_name"),
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
        )
        Meta(joinNonBlank(" · ", record.textOf("productcategory_name"), record.textOf("product_model")))
        Meta(
            record.textOf("fault_text", "fault", "detail", "description"),
            maxLines = 2,
        )
        Meta(labeled("维修人", record.textOf("repairman_name")), style = IOS.Caption2)
    }
}

@Composable
private fun ReturnProductRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("return_number"), Modifier.weight(1f))
            if (record.int("quantity") > 0) {
                Amount("× ${record.int("quantity")}")
            }
        }
        Meta(
            record.textOf("customer_name"),
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
        )
        Meta(joinNonBlank(" · ", record.textOf("product_name"), record.textOf("product_model")))
        Meta(record.textOf("reason"), maxLines = 2)
        Meta(labeled("返件日期", record.textOf("date")), style = IOS.Caption2)
    }
}

@Composable
private fun FlowArchiveRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val status = record.textOf("status_display")
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("serial_number"), Modifier.weight(1f))
            if (status.isNotBlank()) StatusBadge(status, statusColor(status))
        }
        Meta(joinNonBlank(" · ", record.textOf("productcategory_name"), record.textOf("product_model")))
        Meta(labeled("客户", record.textOf("customer_name")))
        Meta(
            joinNonBlank(
                " · ",
                labeled("经手人", record.textOf("handler_name")),
                labeled("入库", record.textOf("stock_date")),
            ),
            style = IOS.Caption2,
        )
    }
}

@Composable
private fun FlowOutRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val returned = record.boolOf("returned")
    val status = if (returned) "已返回" else record.textOf("status_display")
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("flow_number"), Modifier.weight(1f))
            if (status.isNotBlank()) StatusBadge(status, if (returned) IOS.Green else IOS.Blue)
        }
        Meta(labeled("序列号", record.textOf("archive_serial")))
        Meta(labeled("客户", record.textOf("customer_name")))
        val express = record.textOf("express_number")
        Meta(
            labeled("寄出", record.textOf("ship_date", "date")) +
                (if (express.isBlank()) "" else " · 快递：$express"),
            style = IOS.Caption2,
        )
    }
}

@Composable
private fun FlowReturnRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    val result = record.textOf("result_status_display")
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("flow_number").ifBlank { "流水号" }, Modifier.weight(1f))
            if (result.isNotBlank()) StatusBadge(result, IOS.Orange)
        }
        Meta("原序列号：${record.textOf("snapshot_serial").ifBlank { "-" }}")
        Meta(labeled("新序列号", record.textOf("new_archive_serial")))
        Meta(labeled("关联售后单", record.textOf("service_number")), style = IOS.Caption2)
        Meta(
            labeled("返回日期", record.textOf("actual_return_date", "date")) +
                record.textOf("customer_name").let { if (it.isBlank()) "" else " · $it" },
            style = IOS.Caption2,
        )
    }
}

@Composable
private fun ContractFileRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("name"), Modifier.weight(1f))
        }
        Meta(labeled("计划", record.textOf("plan_number")))
        Meta(
            joinNonBlank(
                " · ",
                record.textOf("productcategory_name"),
                record.textOf("product_model"),
                record.int("quantity").takeIf { it > 0 }?.let { "数量 $it" } ?: "",
            ),
        )
        Meta(record.textOf("file"), style = IOS.Caption2)
    }
}

@Composable
private fun ProductLabelRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            RowTitle(record.textOf("product_model", "product_name"), Modifier.weight(1f))
        }
        Meta(record.textOf("productcategory_name"))
        val label = record.textOf("label")
        val value = record.textOf("value")
        Meta(if (label.isBlank()) value else "$label：$value", style = IOS.Subheadline, color = MaterialTheme.colorScheme.onSurface)
    }
}

@Composable
private fun LogRow(record: AdminRecord, shape: Shape, showDivider: Boolean, onClick: () -> Unit) {
    RecordRowShell(shape, showDivider, 14.dp, onClick) {
        Meta(
            record.textOf("action", "remark", "content").ifBlank { "操作记录" },
            color = MaterialTheme.colorScheme.onSurface,
            style = IOS.Subheadline,
            maxLines = 2,
        )
        Meta(
            joinNonBlank(" · ", record.textOf("user_name", "operator_name"), record.textOf("created_at", "create_time")),
            style = IOS.Caption2,
        )
    }
}

@Composable
private fun RowTitle(text: String, modifier: Modifier = Modifier) {
    Text(
        text.ifBlank { "-" },
        style = IOS.Headline,
        modifier = modifier,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
    )
}

@Composable
private fun Amount(text: String, color: Color = Color.Unspecified) {
    Text(text, style = IOS.SubheadlineSemibold, color = color, maxLines = 1)
}

@Composable
private fun Meta(
    text: String,
    modifier: Modifier = Modifier,
    color: Color? = null,
    style: TextStyle = IOS.Caption,
    maxLines: Int = 1,
) {
    if (text.isBlank()) return
    Text(
        text,
        style = style,
        color = color ?: MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier,
        maxLines = maxLines,
        overflow = TextOverflow.Ellipsis,
    )
}

@Composable
private fun ProgressBlock(label: String, percent: Int, color: Color, modifier: Modifier = Modifier) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(label, style = IOS.Caption2, color = MaterialTheme.colorScheme.onSurfaceVariant)
        LinearProgressIndicator(
            progress = { percent / 100f },
            modifier = Modifier.fillMaxWidth().height(4.dp).clip(RoundedCornerShape(2.dp)),
            color = color,
            trackColor = MaterialTheme.colorScheme.surfaceVariant,
            strokeCap = StrokeCap.Round,
        )
    }
}

private fun AdminRecord.textOf(vararg keys: String): String {
    for (key in keys) {
        val value = string(key).trim()
        if (value.isNotBlank() && value != "null" && value != "-") return value
    }
    return ""
}

private fun AdminRecord.boolOf(key: String): Boolean {
    val value = string(key).trim()
    return value == "是" || value.equals("true", ignoreCase = true)
}

private fun AdminRecord.statusText(): String {
    val display = textOf("status_display", "completed_status_display", "result_status_display")
    if (display.isNotBlank()) return display
    return when (int("status")) {
        1 -> "待处理"
        2 -> "进行中"
        3 -> "已完成"
        else -> ""
    }
}

private fun statusColor(text: String): Color = when {
    text.contains("完成") || text.contains("已回") || text.contains("已开") ||
        text.contains("正常") || text.contains("合格") || text.contains("已返回") -> IOS.Green
    text.contains("逾期") || text.contains("异常") || text.contains("不合格") || text.contains("停") -> IOS.Red
    text.contains("部分") || text.contains("待") || text.contains("未") -> IOS.Orange
    text.contains("中") || text.contains("已派") || text.contains("生产") -> IOS.Blue
    else -> IOS.Gray
}

private fun adminSubtitle(module: ModuleDefinition, record: AdminRecord): String {
    val values = when (module.key) {
        "customer" -> listOf(
            "业务经理" to record.textOf("saler_name"),
            "电话" to record.textOf("phone"),
            "地址" to record.textOf("address"),
        )
        "product" -> listOf(
            "产品分类" to record.textOf("category_name"),
            "仓库" to record.textOf("warehouse_name"),
            "描述" to record.textOf("description"),
        )
        "user" -> listOf(
            "角色" to record.textOf("role_display", "role_name"),
            "手机" to record.textOf("phone"),
            "部门" to record.textOf("department_name"),
        )
        "announcement" -> listOf(
            "类型" to record.textOf("kind_display", "kind"),
            "发布" to record.textOf("is_active"),
            "时间" to record.textOf("publish_time", "create_time"),
        )
        else -> module.columns.drop(1).map { column ->
            column.title to record.textOf(column.key)
        }
    }
    return values.mapNotNull { (title, value) ->
        if (value.isBlank()) null else "$title：$value"
    }.joinToString("  ")
}

private fun money(value: Double, decimals: Boolean = true): String =
    "¥" + String.format(Locale.CHINA, if (decimals) "%,.2f" else "%,.0f", value)

private fun labeled(label: String, value: String): String =
    if (value.isBlank()) "" else "$label $value"

private fun joinNonBlank(separator: String, vararg values: String): String =
    values.filter { it.isNotBlank() }.joinToString(separator)
