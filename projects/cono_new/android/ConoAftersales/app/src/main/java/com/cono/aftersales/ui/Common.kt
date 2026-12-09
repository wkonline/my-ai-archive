package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Inbox
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.cono.aftersales.data.AdminRecord
import com.cono.aftersales.data.ModuleDefinition

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PageScaffold(
    title: String,
    onBack: (() -> Unit)? = null,
    actions: @Composable RowScope.() -> Unit = {},
    content: @Composable (PaddingValues) -> Unit,
) {
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            Column {
                CenterAlignedTopAppBar(
                    title = { Text(title, style = IOS.NavTitle, maxLines = 1) },
                    navigationIcon = {
                        if (onBack != null) {
                            IconButton(onClick = onBack) {
                                Icon(
                                    Icons.AutoMirrored.Filled.ArrowBack,
                                    contentDescription = "返回",
                                    tint = IOS.Accent,
                                )
                            }
                        }
                    },
                    actions = actions,
                    colors = TopAppBarDefaults.topAppBarColors(
                        containerColor = MaterialTheme.colorScheme.surface,
                        titleContentColor = MaterialTheme.colorScheme.onSurface,
                        navigationIconContentColor = IOS.Accent,
                        actionIconContentColor = IOS.Accent,
                    ),
                )
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f))
            }
        },
        content = content,
    )
}

/** 主 Tab 页的大标题，对应 iOS navigationTitle 的大标题样式。 */
@Composable
fun LargeTitle(title: String, modifier: Modifier = Modifier) {
    Text(
        title,
        style = IOS.LargeTitle,
        color = MaterialTheme.colorScheme.onBackground,
        modifier = modifier.padding(horizontal = 16.dp, vertical = 6.dp),
    )
}

@Composable
fun PageSurface(content: @Composable () -> Unit) {
    Box(Modifier.fillMaxSize().background(pageGradientBrush())) { content() }
}

@Composable
fun SectionCard(
    title: String? = null,
    icon: ImageVector? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(IOS.Corner))
            .background(MaterialTheme.colorScheme.surface)
            .border(
                1.dp,
                MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f),
                RoundedCornerShape(IOS.Corner),
            ),
    ) {
        if (title != null) {
            Row(
                Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 14.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(7.dp),
            ) {
                if (icon != null) {
                    Icon(icon, contentDescription = null, tint = IOS.Accent, modifier = Modifier.size(14.dp))
                }
                Text(title, style = IOS.Footnote, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        Column(
            Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            content = content,
        )
    }
}

@Composable
fun ModuleTile(module: ModuleDefinition, onClick: () -> Unit, modifier: Modifier = Modifier) {
    val tint = moduleTint(module.key)
    Column(
        modifier.fillMaxWidth()
            .clip(RoundedCornerShape(IOS.TileCorner))
            .background(MaterialTheme.colorScheme.surfaceVariant)
            .border(
                1.dp,
                MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f),
                RoundedCornerShape(IOS.TileCorner),
            )
            .clickable(onClick = onClick)
            .padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(9.dp),
    ) {
        Box(
            Modifier.size(38.dp).clip(RoundedCornerShape(12.dp)).background(tint.copy(alpha = 0.13f)),
            contentAlignment = Alignment.Center,
        ) {
            Icon(moduleIcon(module.key), contentDescription = null, tint = tint, modifier = Modifier.size(19.dp))
        }
        Text(module.title, style = IOS.SubheadlineSemibold, maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(
            module.subtitle,
            style = IOS.Caption2,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
fun TwoColumnModules(modules: List<ModuleDefinition>, onClick: (ModuleDefinition) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        modules.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                row.forEach { module ->
                    ModuleTile(module, onClick = { onClick(module) }, modifier = Modifier.weight(1f))
                }
                if (row.size == 1) Spacer(Modifier.weight(1f))
            }
        }
    }
}

@Composable
fun ModuleLinkRow(
    title: String,
    icon: ImageVector,
    tint: Color = IOS.Accent,
    onClick: () -> Unit,
) {
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).padding(vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier.size(34.dp).clip(RoundedCornerShape(10.dp)).background(tint.copy(alpha = 0.13f)),
            contentAlignment = Alignment.Center,
        ) {
            Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(17.dp))
        }
        Text(title, style = IOS.SubheadlineMedium, modifier = Modifier.weight(1f))
        Icon(
            Icons.Filled.ChevronRight,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.55f),
            modifier = Modifier.size(14.dp),
        )
    }
}

@Composable
fun HubTile(title: String, subtitle: String, icon: ImageVector, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(IOS.TileCorner))
            .background(MaterialTheme.colorScheme.surface)
            .border(1.dp, MaterialTheme.colorScheme.onSurface.copy(alpha = 0.045f), RoundedCornerShape(IOS.TileCorner))
            .clickable(onClick = onClick)
            .padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            Modifier.size(44.dp).clip(RoundedCornerShape(12.dp)).background(IOS.Accent.copy(alpha = 0.13f)),
            contentAlignment = Alignment.Center,
        ) {
            Icon(icon, contentDescription = null, tint = IOS.Accent, modifier = Modifier.size(21.dp))
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title, style = IOS.Headline)
            Text(
                subtitle,
                style = IOS.Caption,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Icon(
            Icons.Filled.ChevronRight,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.55f),
            modifier = Modifier.size(14.dp),
        )
    }
}

@Composable
fun PrimaryButton(
    text: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
    loading: Boolean = false,
) {
    Box(
        Modifier.fillMaxWidth()
            .height(50.dp)
            .clip(RoundedCornerShape(IOS.ButtonCorner))
            .background(if (enabled) ConoGradient else SolidColor(MaterialTheme.colorScheme.outline))
            .clickable(enabled = enabled && !loading, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.size(20.dp),
                color = Color.White,
                strokeWidth = 2.dp,
            )
        } else {
            Text(text, style = IOS.Headline, color = Color.White)
        }
    }
}

@Composable
fun LoadingView(message: String = "加载中…") {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            CircularProgressIndicator(color = IOS.Accent)
            Text(message, style = IOS.Subheadline, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
fun EmptyView(message: String) {
    EmptyStateView(icon = Icons.Filled.Inbox, title = message)
}

@Composable
fun EmptyStateView(icon: ImageVector, title: String, message: String? = null) {
    Column(
        Modifier.fillMaxWidth().padding(vertical = 36.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Box(
            Modifier.size(64.dp).clip(CircleShape).background(IOS.AccentSoft),
            contentAlignment = Alignment.Center,
        ) {
            Icon(icon, contentDescription = null, tint = IOS.Accent, modifier = Modifier.size(26.dp))
        }
        Text(title, style = IOS.SubheadlineSemibold)
        if (message != null) {
            Text(
                message,
                style = IOS.Caption,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
fun ErrorView(message: String, onRetry: () -> Unit) {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(message, style = IOS.Subheadline, color = MaterialTheme.colorScheme.error)
            OutlinedButton(onClick = onRetry) { Text("重试") }
        }
    }
}

@Composable
fun IOSSearchField(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    onSubmit: () -> Unit,
    modifier: Modifier = Modifier,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        placeholder = { Text(placeholder, style = IOS.Subheadline, color = MaterialTheme.colorScheme.onSurfaceVariant) },
        leadingIcon = {
            Icon(
                Icons.Filled.Search,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(18.dp),
            )
        },
        singleLine = true,
        textStyle = IOS.Subheadline,
        shape = RoundedCornerShape(10.dp),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { onSubmit() }),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = MaterialTheme.colorScheme.surfaceVariant,
            unfocusedContainerColor = MaterialTheme.colorScheme.surfaceVariant,
            focusedBorderColor = Color.Transparent,
            unfocusedBorderColor = Color.Transparent,
        ),
    )
}

@Composable
fun IOSFormField(
    label: String,
    value: String,
    onValueChange: (String) -> Unit,
    singleLine: Boolean = true,
    minLines: Int = 1,
    placeholder: String? = null,
    visualTransformation: VisualTransformation = VisualTransformation.None,
    keyboardOptions: KeyboardOptions = KeyboardOptions.Default,
    trailing: @Composable (() -> Unit)? = null,
) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Text(label, style = IOS.Caption, color = MaterialTheme.colorScheme.onSurfaceVariant)
        OutlinedTextField(
            value = value,
            onValueChange = onValueChange,
            modifier = Modifier.fillMaxWidth(),
            singleLine = singleLine,
            minLines = minLines,
            placeholder = if (placeholder != null) {
                { Text(placeholder, style = IOS.Subheadline, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            } else {
                null
            },
            textStyle = IOS.Subheadline,
            shape = RoundedCornerShape(10.dp),
            visualTransformation = visualTransformation,
            keyboardOptions = keyboardOptions,
            trailingIcon = trailing,
            colors = OutlinedTextFieldDefaults.colors(
                focusedContainerColor = MaterialTheme.colorScheme.surfaceVariant,
                unfocusedContainerColor = MaterialTheme.colorScheme.surfaceVariant,
                focusedBorderColor = Color.Transparent,
                unfocusedBorderColor = Color.Transparent,
            ),
        )
    }
}

@Composable
fun StatusBadge(text: String, color: Color) {
    Text(
        text,
        style = IOS.Caption2.copy(fontWeight = FontWeight.Medium),
        color = color,
        modifier = Modifier
            .clip(CircleShape)
            .background(color.copy(alpha = 0.12f))
            .padding(horizontal = 7.dp, vertical = 3.dp),
    )
}

@Composable
fun InfoRow(title: String, value: String?) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(
            title,
            style = IOS.Subheadline,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.width(82.dp),
        )
        Text(value?.takeIf { it.isNotBlank() } ?: "-", style = IOS.Subheadline, modifier = Modifier.weight(1f))
    }
}

data class ModuleTabItem(val id: String, val title: String, val icon: ImageVector, val color: Color)

/** iOS ModuleTabBar：横向滚动的胶囊二级导航。 */
@Composable
fun ModuleTabBar(items: List<ModuleTabItem>, selection: String, onSelect: (String) -> Unit) {
    Column {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items.forEach { item ->
                val selected = item.id == selection
                Row(
                    Modifier
                        .clip(CircleShape)
                        .background(if (selected) item.color else item.color.copy(alpha = 0.10f))
                        .clickable { onSelect(item.id) }
                        .padding(horizontal = 13.dp, vertical = 9.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Icon(
                        item.icon,
                        contentDescription = null,
                        tint = if (selected) Color.White else item.color,
                        modifier = Modifier.size(14.dp),
                    )
                    Text(
                        item.title,
                        style = if (selected) IOS.SubheadlineSemibold else IOS.SubheadlineMedium,
                        color = if (selected) Color.White else item.color,
                    )
                }
            }
        }
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f))
    }
}

fun primaryText(module: ModuleDefinition, record: AdminRecord): String {
    val preferred = when (module.key) {
        "contract" -> listOf("contract_number")
        "contractProduct" -> listOf("contract_number")
        "collection", "invoice" -> listOf("customer_name")
        "plan" -> listOf("plan_number")
        "task" -> listOf("task_number")
        "delivery" -> listOf("delivery_number", "customer_name")
        "service", "servicedetail" -> listOf("service_number")
        "returnProduct" -> listOf("return_number")
        "flowArchive" -> listOf("serial_number")
        "flowOut", "flowReturn" -> listOf("flow_number")
        "customer" -> listOf("company_name", "name")
        "product" -> listOf("model", "name")
        "productCategory", "warehouse" -> listOf("name")
        "department" -> listOf("title", "name")
        "user" -> listOf("username", "name")
        "role" -> listOf("name", "key")
        "announcement" -> listOf("title")
        "log" -> listOf("action", "remark", "content")
        "contractFile" -> listOf("name")
        "productLabel" -> listOf("product_model", "product")
        else -> emptyList()
    }
    preferred.firstNotNullOfOrNull { key ->
        record.string(key).takeIf { it.isNotBlank() }
    }?.let { return it }
    module.columns.firstOrNull()?.key?.let { key ->
        val value = record.string(key)
        if (value.isNotBlank()) return value
    }
    return record.string("name").ifBlank {
        record.string("title").ifBlank {
            record.string("username").ifBlank { module.title }
        }
    }
}

fun subtitleText(module: ModuleDefinition, record: AdminRecord): String =
    module.columns.drop(1).mapNotNull { column ->
        val value = record.string(column.key)
        if (value.isBlank()) null else "${column.title}：$value"
    }.joinToString("  ")
