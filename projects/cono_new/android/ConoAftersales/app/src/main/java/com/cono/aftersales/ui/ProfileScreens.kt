package com.cono.aftersales.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.BusinessCenter
import androidx.compose.material.icons.filled.ChevronRight
import androidx.compose.material.icons.filled.Dns
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Factory
import androidx.compose.material.icons.filled.GridView
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.MenuAnchorType
import androidx.compose.material3.OutlinedButton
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.BuildConfig
import com.cono.aftersales.data.ConoRepository
import com.cono.aftersales.data.ModuleCategory
import com.cono.aftersales.data.OptionItem
import com.cono.aftersales.data.SessionStore
import com.cono.aftersales.data.UserInfo
import com.cono.aftersales.modules.ModuleCatalog
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import javax.inject.Inject

@Composable
fun ProfileScreen(
    user: UserInfo?,
    serverUrl: String,
    onOpenModule: (String) -> Unit,
    onEditProfile: () -> Unit,
    onChangePassword: () -> Unit,
    onServer: () -> Unit,
    onLogout: () -> Unit,
) {
    var showLogout by remember { mutableStateOf(false) }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Box(
            Modifier.fillMaxWidth()
                .background(ConoGradient, RoundedCornerShape(20.dp))
                .padding(18.dp),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    user?.displayName ?: "未登录",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    color = Color.White,
                )
                Text(
                    user?.roleLabel ?: "",
                    color = Color.White.copy(alpha = 0.85f),
                )
                Text(
                    "服务器：$serverUrl",
                    style = MaterialTheme.typography.bodySmall,
                    color = Color.White.copy(alpha = 0.75f),
                )
            }
        }
        SectionCard("账号", Icons.Filled.Person) {
            Column {
                ProfileRow("修改资料", Icons.Filled.Edit, onEditProfile)
                HorizontalDivider()
                ProfileRow("修改密码", Icons.Filled.Lock, onChangePassword)
                HorizontalDivider()
                ProfileRow("服务器地址", Icons.Filled.Dns, onServer)
            }
        }
        listOf(
            ModuleCategory.Basic,
            ModuleCategory.Business,
            ModuleCategory.Production,
            ModuleCategory.Service,
            ModuleCategory.System,
        ).forEach { category ->
            val modules = ModuleCatalog.forCategory(category, user)
            if (modules.isNotEmpty()) {
                SectionCard(category.label, iconForCategory(category)) {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        modules.forEach { module ->
                            ModuleTile(module, onClick = { onOpenModule(module.key) })
                        }
                    }
                }
            }
        }
        SectionCard("关于", Icons.Filled.Info) {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("App")
                    Text("科诺")
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text("版本")
                    Text(BuildConfig.VERSION_NAME)
                }
            }
        }
        OutlinedButton(
            onClick = { showLogout = true },
            modifier = Modifier.fillMaxWidth(),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.error),
        ) {
            Text("退出登录")
        }
        Spacer(Modifier.height(8.dp))
    }
    if (showLogout) {
        AlertDialog(
            onDismissRequest = { showLogout = false },
            title = { Text("退出登录") },
            text = { Text("确定退出当前账号吗？") },
            confirmButton = {
                TextButton(onClick = {
                    showLogout = false
                    onLogout()
                }) { Text("退出") }
            },
            dismissButton = { TextButton(onClick = { showLogout = false }) { Text("取消") } },
        )
    }
}

@Composable
private fun ProfileRow(title: String, icon: ImageVector, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).padding(vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
        Text(title, modifier = Modifier.weight(1f))
        Icon(
            Icons.Filled.ChevronRight,
            contentDescription = null,
            tint = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

private fun iconForCategory(category: ModuleCategory): ImageVector = when (category) {
    ModuleCategory.Basic -> Icons.Filled.GridView
    ModuleCategory.Business -> Icons.Filled.BusinessCenter
    ModuleCategory.Production -> Icons.Filled.Factory
    ModuleCategory.Service -> Icons.Filled.Build
    ModuleCategory.System -> Icons.Filled.Settings
}

@HiltViewModel
class ProfileEditViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var username by mutableStateOf("")
    var gender by mutableStateOf("1")
    var phone by mutableStateOf("")
    var idNumber by mutableStateOf("")
    var address by mutableStateOf("")
    var departmentId by mutableStateOf("")
    var departments by mutableStateOf<List<OptionItem>>(emptyList())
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
                val me = repo.me() as? JsonObject
                username = me?.get("username")?.jsonPrimitive?.contentOrNull ?: ""
                gender = me?.get("gender")?.jsonPrimitive?.contentOrNull ?: "1"
                phone = me?.get("phone")?.jsonPrimitive?.contentOrNull ?: ""
                idNumber = me?.get("id_number")?.jsonPrimitive?.contentOrNull ?: ""
                address = me?.get("address")?.jsonPrimitive?.contentOrNull ?: ""
                departmentId = me?.get("department")?.jsonPrimitive?.contentOrNull ?: ""
                val options = repo.profileOptions() as? JsonObject
                val deps = options?.get("departments") as? JsonArray
                departments = deps?.mapNotNull { item ->
                    val obj = item as? JsonObject ?: return@mapNotNull null
                    val id = obj["id"]?.jsonPrimitive?.contentOrNull ?: return@mapNotNull null
                    val title = obj["title"]?.jsonPrimitive?.contentOrNull ?: id
                    OptionItem(id, title)
                } ?: emptyList()
            } catch (e: Exception) {
                error = e.message ?: "加载失败"
            } finally {
                loading = false
            }
        }
    }

    fun save() {
        if (saving) return
        if (username.isBlank()) {
            error = "请填写姓名"
            return
        }
        saving = true
        error = null
        viewModelScope.launch {
            try {
                val payload = buildJsonObject {
                    put("username", username)
                    put("gender", gender.toIntOrNull() ?: 1)
                    put("phone", phone)
                    put("id_number", idNumber)
                    put("address", address)
                    departmentId.toIntOrNull()?.let { put("department", it) }
                }
                repo.updateProfile(payload)
                repo.session.user = repo.session.user?.copy(username = username)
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
fun ProfileEditScreen(onBack: () -> Unit, viewModel: ProfileEditViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onBack()
    }
    PageScaffold(
        title = "修改资料",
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
                    value = viewModel.username,
                    onValueChange = { viewModel.username = it },
                    label = { Text("姓名") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                SimpleDropdown(
                    label = "性别",
                    selectedId = viewModel.gender,
                    options = listOf(OptionItem("1", "男"), OptionItem("2", "女")),
                    onSelect = { viewModel.gender = it },
                )
                OutlinedTextField(
                    value = viewModel.phone,
                    onValueChange = { viewModel.phone = it },
                    label = { Text("手机号") },
                    singleLine = true,
                    keyboardOptions = androidx.compose.foundation.text.KeyboardOptions(keyboardType = KeyboardType.Phone),
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = viewModel.idNumber,
                    onValueChange = { viewModel.idNumber = it },
                    label = { Text("身份证号") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                SimpleDropdown(
                    label = "部门",
                    selectedId = viewModel.departmentId,
                    options = viewModel.departments,
                    onSelect = { viewModel.departmentId = it },
                )
                OutlinedTextField(
                    value = viewModel.address,
                    onValueChange = { viewModel.address = it },
                    label = { Text("地址") },
                    minLines = 2,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SimpleDropdown(
    label: String,
    selectedId: String,
    options: List<OptionItem>,
    onSelect: (String) -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    val selected = options.firstOrNull { it.id == selectedId }
    ExposedDropdownMenuBox(expanded = expanded, onExpandedChange = { expanded = it }) {
        OutlinedTextField(
            value = selected?.label ?: "",
            onValueChange = {},
            readOnly = true,
            label = { Text(label) },
            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = expanded) },
            modifier = Modifier.menuAnchor(MenuAnchorType.PrimaryNotEditable).fillMaxWidth(),
        )
        ExposedDropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            options.forEach { option ->
                DropdownMenuItem(
                    text = { Text(option.label) },
                    onClick = {
                        onSelect(option.id)
                        expanded = false
                    },
                )
            }
        }
    }
}

@HiltViewModel
class PasswordViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var old by mutableStateOf("")
    var new by mutableStateOf("")
    var confirm by mutableStateOf("")
    var saving by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var saved by mutableStateOf(false)
        private set

    fun save() {
        if (saving) return
        error = null
        if (old.isBlank() || new.isBlank()) {
            error = "请填写原密码和新密码"
            return
        }
        if (new != confirm) {
            error = "两次输入的新密码不一致"
            return
        }
        saving = true
        viewModelScope.launch {
            try {
                repo.changePassword(old, new)
                saved = true
            } catch (e: Exception) {
                error = e.message ?: "修改失败"
            } finally {
                saving = false
            }
        }
    }
}

@Composable
fun PasswordChangeScreen(onBack: () -> Unit, viewModel: PasswordViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.saved) {
        if (viewModel.saved) onBack()
    }
    PageScaffold(
        title = "修改密码",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.save() }, enabled = !viewModel.saving) {
                if (viewModel.saving) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else Text("保存")
            }
        },
    ) { padding ->
        Column(
            Modifier.padding(padding).fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            OutlinedTextField(
                value = viewModel.old,
                onValueChange = { viewModel.old = it },
                label = { Text("原密码") },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = viewModel.new,
                onValueChange = { viewModel.new = it },
                label = { Text("新密码") },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = viewModel.confirm,
                onValueChange = { viewModel.confirm = it },
                label = { Text("确认新密码") },
                singleLine = true,
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(),
            )
            Text(
                "修改成功后需要重新登录。",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@HiltViewModel
class ServerViewModel @Inject constructor(val session: SessionStore) : ViewModel() {
    var server by mutableStateOf(session.serverUrl)
    var error by mutableStateOf<String?>(null)
        private set
    var changed by mutableStateOf(false)
        private set

    fun save() {
        val value = server.trim().trimEnd('/')
        if (!value.startsWith("http://") && !value.startsWith("https://")) {
            error = "地址需以 http:// 或 https:// 开头"
            return
        }
        if (value == session.serverUrl) return
        session.serverUrl = value
        session.clearSession()
        changed = true
    }
}

@Composable
fun ServerSettingScreen(onBack: () -> Unit, onLoggedOut: () -> Unit, viewModel: ServerViewModel = hiltViewModel()) {
    LaunchedEffect(viewModel.changed) {
        if (viewModel.changed) onLoggedOut()
    }
    PageScaffold(
        title = "服务器地址",
        onBack = onBack,
        actions = {
            TextButton(onClick = { viewModel.save() }) { Text("保存") }
        },
    ) { padding ->
        Column(
            Modifier.padding(padding).fillMaxSize().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            viewModel.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
            OutlinedTextField(
                value = viewModel.server,
                onValueChange = { viewModel.server = it },
                label = { Text("服务器地址") },
                placeholder = { Text(SessionStore.DEFAULT_SERVER) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Text(
                "手机需要和服务器在同一局域网。修改地址后需要重新登录。",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Button(onClick = { viewModel.save() }, modifier = Modifier.fillMaxWidth()) {
                Text("保存并重新登录")
            }
        }
    }
}
