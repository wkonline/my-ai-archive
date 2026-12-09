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
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.width
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import coil.compose.AsyncImage
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.draw.shadow
import androidx.compose.material.icons.filled.VpnKey
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Logout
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
    viewModel: ProfileViewModel = hiltViewModel(),
    onOpenModule: (String) -> Unit,
    onEditProfile: () -> Unit,
    onChangePassword: () -> Unit,
    onServer: () -> Unit,
    onLogout: () -> Unit,
) {
    var showLogout by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { viewModel.load() }
    val me = viewModel.me
    val avatar = me?.get("avatar")?.jsonPrimitive?.contentOrNull ?: user?.avatar
    val name = me?.get("name")?.jsonPrimitive?.contentOrNull?.takeIf { it.isNotBlank() }
        ?: me?.get("username")?.jsonPrimitive?.contentOrNull?.takeIf { it.isNotBlank() }
        ?: user?.displayName
        ?: "未登录"
    val role = me?.get("role_display")?.jsonPrimitive?.contentOrNull?.takeIf { it.isNotBlank() }
        ?: user?.roleLabel
        ?: ""
    val department = me?.get("department_name")?.jsonPrimitive?.contentOrNull
        ?: user?.department
        ?: ""

    PageSurface {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            LargeTitle("我的")
            Column(
                Modifier.padding(horizontal = 16.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                ProfileHeaderCard(
                    name = name,
                    role = role,
                    department = department,
                    server = serverUrl,
                    avatar = avatar,
                    serverUrl = serverUrl,
                )

                SectionCard("账号", Icons.Filled.Person) {
                    Column {
                        ModuleLinkRow("修改资料", Icons.Filled.Edit, IOS.Blue, onEditProfile)
                        HorizontalDivider(
                            Modifier.padding(start = 46.dp),
                            color = MaterialTheme.colorScheme.outlineVariant,
                        )
                        ModuleLinkRow("修改密码", Icons.Filled.Lock, IOS.Orange, onChangePassword)
                        HorizontalDivider(
                            Modifier.padding(start = 46.dp),
                            color = MaterialTheme.colorScheme.outlineVariant,
                        )
                        ModuleLinkRow("服务器地址", Icons.Filled.Dns, IOS.Gray, onServer)
                    }
                }

                profileCategories.forEach { (label, keys, icon) ->
                    val modules = keys.mapNotNull { key ->
                        ModuleCatalog.all.firstOrNull { it.key == key && it.visible(user) }
                    }
                    if (modules.isNotEmpty()) {
                        SectionCard(label, icon) {
                            TwoColumnModules(modules) { onOpenModule(it.key) }
                        }
                    }
                }

                SectionCard("关于", Icons.Filled.Info) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("App", style = IOS.Subheadline)
                        Text("科诺", style = IOS.Subheadline, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                        Text("版本", style = IOS.Subheadline)
                        Text(
                            BuildConfig.VERSION_NAME,
                            style = IOS.Subheadline,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }

                Row(
                    Modifier.fillMaxWidth()
                        .clip(RoundedCornerShape(16.dp))
                        .background(MaterialTheme.colorScheme.surface)
                        .clickable { showLogout = true }
                        .padding(vertical = 14.dp),
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Filled.Logout, contentDescription = null, tint = IOS.Red, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("退出登录", style = IOS.SubheadlineSemibold, color = IOS.Red)
                }
                Spacer(Modifier.height(8.dp))
            }
        }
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

private data class ProfileCategory(val label: String, val keys: List<String>, val icon: ImageVector)

private val profileCategories = listOf(
    ProfileCategory(
        "基础资料",
        listOf("customer", "product", "productCategory", "warehouse", "department", "company"),
        Icons.Filled.GridView,
    ),
    ProfileCategory("业务单据", listOf("accounts"), Icons.Filled.BusinessCenter),
    ProfileCategory("生产交付", listOf("contractFile", "productLabel"), Icons.Filled.Build),
    ProfileCategory(
        "系统设置",
        listOf("systemSetting", "user", "role", "announcement", "log", "backup", "accountVault"),
        Icons.Filled.Settings,
    ),
)

@Composable
private fun ProfileHeaderCard(
    name: String,
    role: String,
    department: String,
    server: String,
    avatar: String?,
    serverUrl: String,
) {
    Column(
        Modifier.fillMaxWidth()
            .shadow(
                elevation = 14.dp,
                shape = RoundedCornerShape(IOS.HeaderCorner),
                ambientColor = IOS.Accent.copy(alpha = 0.25f),
                spotColor = IOS.Accent.copy(alpha = 0.25f),
            )
            .clip(RoundedCornerShape(IOS.HeaderCorner))
            .background(ConoGradient)
            .padding(18.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Box(
                Modifier.size(58.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(Color.White.copy(alpha = 0.22f)),
                contentAlignment = Alignment.Center,
            ) {
                if (!avatar.isNullOrBlank()) {
                    AsyncImage(
                        model = if (avatar.startsWith("http")) avatar else "$serverUrl$avatar",
                        contentDescription = "头像",
                        contentScale = ContentScale.Crop,
                        modifier = Modifier.fillMaxSize(),
                    )
                } else {
                    Text(
                        name.take(1),
                        style = TextStyle(fontSize = 22.sp, fontWeight = FontWeight.Bold),
                        color = Color.White,
                    )
                }
            }
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    name,
                    style = TextStyle(fontSize = 20.sp, fontWeight = FontWeight.Bold),
                    color = Color.White,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    role.ifBlank { "科诺售后服务" },
                    style = IOS.Caption.copy(fontWeight = FontWeight.Medium),
                    color = Color.White.copy(alpha = 0.85f),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                if (department.isNotBlank()) {
                    Text(
                        department,
                        style = IOS.Caption2,
                        color = Color.White.copy(alpha = 0.75f),
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(
                Icons.Filled.Dns,
                contentDescription = null,
                tint = Color.White.copy(alpha = 0.8f),
                modifier = Modifier.size(12.dp),
            )
            Text(
                server,
                style = IOS.Caption2,
                color = Color.White.copy(alpha = 0.8f),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf(Icons.Filled.VpnKey, Icons.Filled.BusinessCenter, Icons.Filled.PhoneAndroid).forEach { icon ->
                Box(
                    Modifier.size(26.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.16f)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(icon, contentDescription = null, tint = Color.White, modifier = Modifier.size(12.dp))
                }
            }
        }
    }
}

@HiltViewModel
class ProfileViewModel @Inject constructor(private val repo: ConoRepository) : ViewModel() {
    var me by mutableStateOf<JsonObject?>(null)
        private set
    var loading by mutableStateOf(true)
        private set

    init { load() }

    fun load() {
        viewModelScope.launch {
            try {
                me = repo.me() as? JsonObject
            } catch (_: Exception) {
            } finally {
                loading = false
            }
        }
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
    var departmentName by mutableStateOf("")
    var roleName by mutableStateOf("")
    var hireDate by mutableStateOf("")
    var avatar by mutableStateOf("")
    var serverUrl by mutableStateOf("")
    var systemAvatars by mutableStateOf<List<String>>(emptyList())
    var uploading by mutableStateOf(false)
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
                val me = repo.me() as? JsonObject
                serverUrl = repo.session.serverUrl
                username = me?.get("username")?.jsonPrimitive?.contentOrNull ?: ""
                gender = me?.get("gender")?.jsonPrimitive?.contentOrNull ?: "1"
                phone = me?.get("phone")?.jsonPrimitive?.contentOrNull ?: ""
                idNumber = me?.get("id_number")?.jsonPrimitive?.contentOrNull ?: ""
                address = me?.get("address")?.jsonPrimitive?.contentOrNull ?: ""
                departmentName = me?.get("department_name")?.jsonPrimitive?.contentOrNull ?: ""
                roleName = me?.get("role_display")?.jsonPrimitive?.contentOrNull
                    ?: me?.get("role")?.jsonPrimitive?.contentOrNull ?: ""
                hireDate = me?.get("create_date")?.jsonPrimitive?.contentOrNull ?: ""
                avatar = me?.get("avatar")?.jsonPrimitive?.contentOrNull ?: ""
                systemAvatars = runCatching { repo.systemAvatars() }.getOrDefault(emptyList())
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
                    put("gender", gender.toIntOrNull() ?: 1)
                    put("phone", phone)
                    put("id_number", idNumber)
                    put("address", address)
                    put("avatar", avatar)
                }
                repo.updateProfile(payload)
                repo.session.user = repo.session.user?.copy(username = username, avatar = avatar.ifBlank { null })
                saved = true
            } catch (e: Exception) {
                error = e.message ?: "保存失败"
            } finally {
                saving = false
            }
        }
    }

    fun uploadAvatar(bytes: ByteArray, fileName: String, mime: String) {
        if (uploading) return
        uploading = true
        error = null
        viewModelScope.launch {
            try {
                val res = repo.uploadAvatar(bytes, fileName, mime) as? JsonObject
                avatar = res?.get("avatar")?.jsonPrimitive?.contentOrNull ?: avatar
            } catch (e: Exception) {
                error = e.message ?: "头像上传失败"
            } finally {
                uploading = false
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun ProfileEditScreen(onBack: () -> Unit, viewModel: ProfileEditViewModel = hiltViewModel()) {
    val context = LocalContext.current
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) {
            val bytes = runCatching { context.contentResolver.openInputStream(uri)?.use { it.readBytes() } }.getOrNull()
            val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
            if (bytes != null) viewModel.uploadAvatar(bytes, "avatar.jpg", mime)
        }
    }
    var showAllAvatars by remember { mutableStateOf(false) }
    val avatarLimit = 12
    val visibleAvatars = if (showAllAvatars) {
        viewModel.systemAvatars
    } else {
        val list = viewModel.systemAvatars.take(avatarLimit).toMutableList()
        if (viewModel.avatar.isNotBlank() &&
            viewModel.avatar in viewModel.systemAvatars &&
            viewModel.avatar !in list && list.isNotEmpty()
        ) {
            list[list.lastIndex] = viewModel.avatar
        }
        list
    }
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
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                    if (viewModel.avatar.isNotBlank()) {
                        AsyncImage(
                            model = "${viewModel.serverUrl}${viewModel.avatar}",
                            contentDescription = "头像",
                            contentScale = ContentScale.Crop,
                            modifier = Modifier.size(72.dp).clip(RoundedCornerShape(8.dp)).background(MaterialTheme.colorScheme.surfaceVariant),
                        )
                    } else {
                        Box(
                            Modifier.size(72.dp).clip(RoundedCornerShape(8.dp)).background(MaterialTheme.colorScheme.primaryContainer),
                            contentAlignment = Alignment.Center,
                        ) {
                            Text(viewModel.username.take(1).uppercase(), style = MaterialTheme.typography.headlineMedium)
                        }
                    }
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        OutlinedButton(onClick = { launcher.launch("image/*") }, enabled = !viewModel.uploading) {
                            if (viewModel.uploading) {
                                CircularProgressIndicator(Modifier.size(16.dp), strokeWidth = 2.dp)
                            } else {
                                Text("上传自定义头像")
                            }
                        }
                        if (viewModel.avatar.isNotBlank()) {
                            TextButton(onClick = { viewModel.avatar = "" }) { Text("使用默认头像") }
                        }
                    }
                }
                if (viewModel.systemAvatars.isNotEmpty()) {
                    Text("系统头像", style = MaterialTheme.typography.titleSmall)
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        visibleAvatars.forEach { path ->
                            val selected = viewModel.avatar == path
                            AsyncImage(
                                model = "${viewModel.serverUrl}${path}",
                                contentDescription = "系统头像",
                                contentScale = ContentScale.Crop,
                                modifier = Modifier
                                    .size(52.dp)
                                    .clip(RoundedCornerShape(8.dp))
                                    .border(
                                        2.dp,
                                        if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant,
                                        RoundedCornerShape(8.dp),
                                    )
                                    .clickable { viewModel.avatar = path },
                            )
                        }
                    }
                    if (viewModel.systemAvatars.size > avatarLimit) {
                        TextButton(onClick = { showAllAvatars = !showAllAvatars }) {
                            Text(if (showAllAvatars) "收起" else "更多（共 ${viewModel.systemAvatars.size} 个）")
                        }
                    }
                }
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        "姓名",
                        modifier = Modifier.width(84.dp),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Text(
                        viewModel.username.ifBlank { "-" },
                        modifier = Modifier.weight(1f),
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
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
                    supportingText = { Text("用于登录和联系") },
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = viewModel.idNumber,
                    onValueChange = { viewModel.idNumber = it },
                    label = { Text("身份证号") },
                    singleLine = true,
                    supportingText = { Text("18 位，用于实名") },
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = viewModel.address,
                    onValueChange = { viewModel.address = it },
                    label = { Text("地址") },
                    minLines = 2,
                    supportingText = { Text("用于寄送") },
                    modifier = Modifier.fillMaxWidth(),
                )
                Text("组织信息", style = MaterialTheme.typography.titleSmall)
                OrgInfoRow("所属部门", viewModel.departmentName)
                OrgInfoRow("所属角色", viewModel.roleName)
                OrgInfoRow("入职时间", viewModel.hireDate)
                Text(
                    "部门、角色、入职时间由管理员在「更多 → 用户管理」中分配。",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun OrgInfoRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(
            label,
            modifier = Modifier.width(84.dp),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            style = MaterialTheme.typography.bodyMedium,
        )
        Text(
            value.ifBlank { "-" },
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.bodyMedium,
        )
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
