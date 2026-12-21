package com.cono.aftersales.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.CreateNewFolder
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.UploadFile
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.FileProvider
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.cono.aftersales.data.ConoRepository
import com.cono.aftersales.data.ProjectContract
import com.cono.aftersales.data.ProjectDocument
import com.cono.aftersales.data.ProjectFolder
import dagger.hilt.android.lifecycle.HiltViewModel
import java.io.File
import javax.inject.Inject
import kotlinx.coroutines.launch

data class ProjectUploadFile(
    val name: String,
    val mime: String,
    val bytes: ByteArray,
)

@HiltViewModel
class ProjectFilesViewModel @Inject constructor(
    private val repo: ConoRepository,
) : ViewModel() {
    var contracts by mutableStateOf<List<ProjectContract>>(emptyList())
        private set
    var selectedContract by mutableStateOf<ProjectContract?>(null)
        private set
    var stack by mutableStateOf<List<ProjectFolder>>(emptyList())
        private set
    var folders by mutableStateOf<List<ProjectFolder>>(emptyList())
        private set
    var documents by mutableStateOf<List<ProjectDocument>>(emptyList())
        private set
    var loading by mutableStateOf(false)
        private set
    var busy by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set

    val canUpload: Boolean get() = repo.session.user?.can("project_file_upload") == true
    val canDelete: Boolean get() = repo.session.user?.can("project_file_delete") == true
    val canDownload: Boolean get() = repo.session.user?.can("project_file_download") == true

    init {
        loadContracts()
    }

    fun reportError(message: String) {
        error = message
    }

    fun clearError() {
        error = null
    }

    fun loadContracts() {
        if (loading) return
        loading = true
        viewModelScope.launch {
            try {
                contracts = repo.projectContracts()
            } catch (e: Exception) {
                error = e.message ?: "加载合同失败"
            } finally {
                loading = false
            }
            contracts.firstOrNull()?.let { select(it) }
        }
    }

    fun select(contract: ProjectContract) {
        selectedContract = contract
        stack = emptyList()
        folders = emptyList()
        documents = emptyList()
        loadContract(contract)
    }

    fun refresh() {
        selectedContract?.let { loadContract(it) }
    }

    fun open(folder: ProjectFolder) {
        val contract = selectedContract ?: return
        stack = stack + folder
        loadFolder(contract, folder.relativePath)
    }

    fun goTo(index: Int) {
        if (index !in stack.indices) return
        stack = stack.take(index + 1)
        val contract = selectedContract ?: return
        stack.lastOrNull()?.let { loadFolder(contract, it.relativePath) }
    }

    fun createFolder(name: String) {
        val contract = selectedContract ?: return
        val current = stack.lastOrNull() ?: return
        val trimmed = name.trim()
        if (trimmed.isEmpty() || busy) return
        busy = true
        viewModelScope.launch {
            try {
                repo.createProjectFolder(contract.id, current.relativePath, trimmed)
                loadFolderNow(contract, current.relativePath)
            } catch (e: Exception) {
                error = e.message ?: "新建文件夹失败"
            } finally {
                busy = false
            }
        }
    }

    fun upload(files: List<ProjectUploadFile>) {
        val contract = selectedContract ?: return
        val current = stack.lastOrNull() ?: return
        if (files.isEmpty() || busy) return
        busy = true
        viewModelScope.launch {
            try {
                files.forEach { file ->
                    repo.uploadProjectFile(
                        contractId = contract.id,
                        folder = current.relativePath,
                        bytes = file.bytes,
                        fileName = file.name,
                        mime = file.mime,
                    )
                }
                loadFolderNow(contract, current.relativePath)
            } catch (e: Exception) {
                error = e.message ?: "上传失败"
            } finally {
                busy = false
            }
        }
    }

    suspend fun download(document: ProjectDocument): ByteArray? = try {
        repo.downloadProjectDocument(document.id)
    } catch (e: Exception) {
        error = e.message ?: "下载失败"
        null
    }

    fun deleteFolder(folder: ProjectFolder) {
        if (busy || folder.isSystem) return
        val contract = selectedContract ?: return
        val current = stack.lastOrNull() ?: return
        busy = true
        viewModelScope.launch {
            try {
                repo.deleteProjectFolder(folder.id)
                loadFolderNow(contract, current.relativePath)
            } catch (e: Exception) {
                error = e.message ?: "删除文件夹失败"
            } finally {
                busy = false
            }
        }
    }

    fun deleteDocument(document: ProjectDocument) {
        if (busy) return
        val contract = selectedContract ?: return
        val current = stack.lastOrNull() ?: return
        busy = true
        viewModelScope.launch {
            try {
                repo.deleteProjectDocument(document.id)
                loadFolderNow(contract, current.relativePath)
            } catch (e: Exception) {
                error = e.message ?: "删除文件失败"
            } finally {
                busy = false
            }
        }
    }

    fun scan() {
        val contract = selectedContract ?: return
        if (busy) return
        busy = true
        viewModelScope.launch {
            try {
                repo.scanProjectFiles(contract.id)
                loadContractNow(contract)
            } catch (e: Exception) {
                error = e.message ?: "检测失败"
            } finally {
                busy = false
            }
        }
    }

    private fun loadContract(contract: ProjectContract) {
        if (loading) return
        loading = true
        viewModelScope.launch {
            try {
                loadContractNow(contract)
            } catch (e: Exception) {
                error = e.message ?: "加载项目资料失败"
            } finally {
                loading = false
            }
        }
    }

    private suspend fun loadContractNow(contract: ProjectContract) {
        var root = repo.projectRoot(contract.id)
        if (root == null) {
            repo.scanProjectFiles(contract.id)
            root = repo.projectRoot(contract.id)
        }
        if (root == null) {
            stack = emptyList()
            folders = emptyList()
            documents = emptyList()
            return
        }
        stack = listOf(root)
        loadFolderNow(contract, root.relativePath)
    }

    private fun loadFolder(contract: ProjectContract, path: String) {
        loading = true
        viewModelScope.launch {
            try {
                loadFolderNow(contract, path)
            } catch (e: Exception) {
                error = e.message ?: "加载目录失败"
            } finally {
                loading = false
            }
        }
    }

    private suspend fun loadFolderNow(contract: ProjectContract, path: String) {
        folders = repo.projectChildren(contract.id, path)
        documents = repo.projectDocuments(contract.id, path)
    }
}

@Composable
fun ProjectFilesScreen(
    onBack: () -> Unit,
    viewModel: ProjectFilesViewModel = hiltViewModel(),
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var contractMenu by remember { mutableStateOf(false) }
    var showFolderDialog by remember { mutableStateOf(false) }
    var folderName by remember { mutableStateOf("") }
    var deleteTarget by remember { mutableStateOf<ProjectDeleteTarget?>(null) }

    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        if (uris.isNotEmpty()) {
            val files = uris.mapNotNull { readUploadFile(context, it) }
            if (files.isEmpty()) {
                viewModel.reportError("读取文件失败")
            } else {
                viewModel.upload(files)
            }
        }
    }

    LaunchedEffect(Unit) {
        if (viewModel.contracts.isEmpty()) viewModel.loadContracts()
    }

    PageScaffold(
        title = "项目资料",
        onBack = onBack,
        actions = {
            IconButton(onClick = { viewModel.scan() }, enabled = !viewModel.busy) {
                Icon(Icons.Filled.Refresh, contentDescription = "检测项目资料")
            }
        },
    ) { padding ->
        Column(
            Modifier.fillMaxSize().background(pageGradientBrush()).padding(padding)
        ) {
            if (viewModel.loading && viewModel.contracts.isEmpty()) {
                LoadingView("加载项目资料…")
            } else if (viewModel.contracts.isEmpty()) {
                EmptyStateView(
                    icon = Icons.Filled.Folder,
                    title = "暂无项目资料",
                    message = "当前账号没有可查看的项目资料合同",
                )
            } else {
                ContractSelector(
                    contracts = viewModel.contracts,
                    selected = viewModel.selectedContract,
                    expanded = contractMenu,
                    onExpandedChange = { contractMenu = it },
                    onSelect = {
                        contractMenu = false
                        viewModel.select(it)
                    },
                )

                if (viewModel.stack.isNotEmpty()) {
                    Breadcrumb(
                        stack = viewModel.stack,
                        onGo = { viewModel.goTo(it) },
                    )
                    ActionRow(
                        canUpload = viewModel.canUpload,
                        busy = viewModel.busy,
                        onUpload = { picker.launch(arrayOf("*/*")) },
                        onCreateFolder = {
                            folderName = ""
                            showFolderDialog = true
                        },
                    )
                    if (viewModel.loading || viewModel.busy) {
                        LinearProgressIndicator(Modifier.fillMaxWidth())
                    }

                    LazyColumn(
                        Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 10.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        if (viewModel.folders.isEmpty() && viewModel.documents.isEmpty()) {
                            item {
                                EmptyStateView(
                                    icon = Icons.Filled.Folder,
                                    title = "当前文件夹为空",
                                    message = "可以上传文件或新建文件夹",
                                )
                            }
                        }
                        items(viewModel.folders, key = { "folder-${it.id}" }) { folder ->
                            FolderRow(
                                folder = folder,
                                canDelete = viewModel.canDelete,
                                onOpen = { viewModel.open(folder) },
                                onDelete = { deleteTarget = ProjectDeleteTarget.Folder(folder) },
                            )
                        }
                        items(viewModel.documents, key = { "document-${it.id}" }) { document ->
                            DocumentRow(
                                document = document,
                                canDownload = viewModel.canDownload,
                                canDelete = viewModel.canDelete,
                                onDownload = {
                                    scope.launch {
                                        val bytes = viewModel.download(document)
                                        if (bytes != null) {
                                            openDownloadedFile(context, document.filename, bytes)
                                                ?.let { viewModel.reportError(it) }
                                        }
                                    }
                                },
                                onDelete = { deleteTarget = ProjectDeleteTarget.Document(document) },
                            )
                        }
                    }
                }
            }
        }
    }

    if (showFolderDialog) {
        AlertDialog(
            onDismissRequest = { showFolderDialog = false },
            title = { Text("新建文件夹") },
            text = {
                OutlinedTextField(
                    value = folderName,
                    onValueChange = { folderName = it },
                    label = { Text("文件夹名称") },
                    singleLine = true,
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        val name = folderName
                        showFolderDialog = false
                        viewModel.createFolder(name)
                    },
                    enabled = folderName.isNotBlank() && !viewModel.busy,
                ) { Text("创建") }
            },
            dismissButton = {
                TextButton(onClick = { showFolderDialog = false }) { Text("取消") }
            },
        )
    }

    deleteTarget?.let { target ->
        AlertDialog(
            onDismissRequest = { deleteTarget = null },
            title = { Text(target.title) },
            text = { Text(target.message) },
            confirmButton = {
                TextButton(
                    onClick = {
                        deleteTarget = null
                        when (target) {
                            is ProjectDeleteTarget.Folder -> viewModel.deleteFolder(target.folder)
                            is ProjectDeleteTarget.Document -> viewModel.deleteDocument(target.document)
                        }
                    },
                ) {
                    Text("删除", color = MaterialTheme.colorScheme.error)
                }
            },
            dismissButton = {
                TextButton(onClick = { deleteTarget = null }) { Text("取消") }
            },
        )
    }

    viewModel.error?.let { message ->
        AlertDialog(
            onDismissRequest = { viewModel.clearError() },
            title = { Text("操作失败") },
            text = { Text(message) },
            confirmButton = {
                TextButton(onClick = { viewModel.clearError() }) { Text("好") }
            },
        )
    }
}

@Composable
private fun ContractSelector(
    contracts: List<ProjectContract>,
    selected: ProjectContract?,
    expanded: Boolean,
    onExpandedChange: (Boolean) -> Unit,
    onSelect: (ProjectContract) -> Unit,
) {
    Box(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 10.dp)) {
        OutlinedButton(
            onClick = { onExpandedChange(true) },
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(14.dp),
        ) {
            Column(Modifier.weight(1f), horizontalAlignment = Alignment.Start) {
                Text(
                    selected?.displayTitle ?: "选择合同",
                    style = IOS.SubheadlineSemibold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    "项目资料按合同目录管理",
                    style = IOS.Caption2,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Icon(Icons.Filled.ExpandMore, contentDescription = null)
        }
        DropdownMenu(
            expanded = expanded,
            onDismissRequest = { onExpandedChange(false) },
        ) {
            contracts.forEach { contract ->
                DropdownMenuItem(
                    text = { Text(contract.displayTitle, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                    trailingIcon = {
                        if (contract.id == selected?.id) {
                            Icon(Icons.Filled.Check, contentDescription = null, tint = IOS.Accent)
                        }
                    },
                    onClick = { onSelect(contract) },
                )
            }
        }
    }
}

@Composable
private fun Breadcrumb(stack: List<ProjectFolder>, onGo: (Int) -> Unit) {
    Row(
        Modifier.fillMaxWidth()
            .horizontalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        stack.forEachIndexed { index, folder ->
            if (index > 0) {
                Text("›", color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            TextButton(
                onClick = { onGo(index) },
                contentPadding = PaddingValues(horizontal = 4.dp, vertical = 2.dp),
            ) {
                Text(
                    folder.name,
                    style = if (index == stack.lastIndex) IOS.CaptionMedium else IOS.Caption,
                    color = if (index == stack.lastIndex) MaterialTheme.colorScheme.onSurface else IOS.Accent,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

@Composable
private fun ActionRow(
    canUpload: Boolean,
    busy: Boolean,
    onUpload: () -> Unit,
    onCreateFolder: () -> Unit,
) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        if (canUpload) {
            Button(
                onClick = onUpload,
                enabled = !busy,
                modifier = Modifier.weight(1f),
                shape = RoundedCornerShape(12.dp),
            ) {
                Icon(Icons.Filled.UploadFile, contentDescription = null, modifier = Modifier.size(17.dp))
                Spacer(Modifier.width(6.dp))
                Text("上传文件", maxLines = 1)
            }
            OutlinedButton(
                onClick = onCreateFolder,
                enabled = !busy,
                modifier = Modifier.weight(1f),
                shape = RoundedCornerShape(12.dp),
            ) {
                Icon(Icons.Filled.CreateNewFolder, contentDescription = null, modifier = Modifier.size(17.dp))
                Spacer(Modifier.width(6.dp))
                Text("新建文件夹", maxLines = 1)
            }
        } else {
            Text(
                "当前账号只能查看和下载项目资料",
                style = IOS.Caption,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun FolderRow(
    folder: ProjectFolder,
    canDelete: Boolean,
    onOpen: () -> Unit,
    onDelete: () -> Unit,
) {
    Row(
        Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface)
            .clickable(onClick = onOpen)
            .padding(horizontal = 14.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Filled.Folder, contentDescription = null, tint = IOS.Blue, modifier = Modifier.size(24.dp))
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(
                folder.name,
                style = IOS.SubheadlineSemibold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                if (folder.fileCount > 0) "${folder.fileCount} 个文件" else "空文件夹",
                style = IOS.Caption2,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (canDelete && !folder.isSystem) {
            IconButton(onClick = onDelete) {
                Icon(
                    Icons.Filled.Delete,
                    contentDescription = "删除文件夹",
                    tint = MaterialTheme.colorScheme.error,
                    modifier = Modifier.size(19.dp),
                )
            }
        } else {
            Text("›", color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun DocumentRow(
    document: ProjectDocument,
    canDownload: Boolean,
    canDelete: Boolean,
    onDownload: () -> Unit,
    onDelete: () -> Unit,
) {
    Row(
        Modifier.fillMaxWidth()
            .clip(RoundedCornerShape(14.dp))
            .background(MaterialTheme.colorScheme.surface)
            .clickable(enabled = canDownload, onClick = onDownload)
            .padding(horizontal = 14.dp, vertical = 11.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(
            documentIcon(document.filename),
            contentDescription = null,
            tint = documentTint(document.filename),
            modifier = Modifier.size(24.dp),
        )
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(
                document.filename,
                style = IOS.SubheadlineSemibold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(formatSize(document.size), style = IOS.Caption2, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (document.mtime.isNotBlank()) {
                    Text(shortTime(document.mtime), style = IOS.Caption2, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                if (document.missing) {
                    Text("文件缺失", style = IOS.Caption2, color = MaterialTheme.colorScheme.error)
                }
            }
        }
        if (canDownload) {
            IconButton(onClick = onDownload) {
                Icon(
                    Icons.Filled.Download,
                    contentDescription = "下载",
                    tint = IOS.Accent,
                    modifier = Modifier.size(19.dp),
                )
            }
        }
        if (canDelete) {
            IconButton(onClick = onDelete) {
                Icon(
                    Icons.Filled.Delete,
                    contentDescription = "删除文件",
                    tint = MaterialTheme.colorScheme.error,
                    modifier = Modifier.size(19.dp),
                )
            }
        }
    }
}

private sealed class ProjectDeleteTarget {
    abstract val title: String
    abstract val message: String

    data class Folder(val folder: ProjectFolder) : ProjectDeleteTarget() {
        override val title get() = "删除文件夹「${folder.name}」？"
        override val message get() = "文件夹必须为空才能删除，删除后不可恢复。"
    }

    data class Document(val document: ProjectDocument) : ProjectDeleteTarget() {
        override val title get() = "删除文件「${document.filename}」？"
        override val message get() = "文件会从共享目录中删除，删除后不可恢复。"
    }
}

private fun readUploadFile(context: Context, uri: Uri): ProjectUploadFile? {
    val bytes = runCatching {
        context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
    }.getOrNull() ?: return null
    val name = queryDisplayName(context, uri)
        ?: uri.lastPathSegment?.substringAfterLast('/')
        ?: "file"
    val mime = context.contentResolver.getType(uri)
        ?: MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substringAfterLast('.', "").lowercase())
        ?: "application/octet-stream"
    return ProjectUploadFile(name, mime, bytes)
}

private fun queryDisplayName(context: Context, uri: Uri): String? {
    return runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
            ?.use { cursor ->
                if (cursor.moveToFirst()) {
                    val index = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (index >= 0) cursor.getString(index) else null
                } else {
                    null
                }
            }
    }.getOrNull()
}

private fun openDownloadedFile(context: Context, filename: String, bytes: ByteArray): String? {
    return try {
        val dir = File(context.cacheDir, "downloads").apply { mkdirs() }
        val safeName = filename.substringAfterLast('/').substringAfterLast('\\').ifBlank { "download" }
        val file = File(dir, safeName)
        file.writeBytes(bytes)
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val mime = MimeTypeMap.getSingleton()
            .getMimeTypeFromExtension(safeName.substringAfterLast('.', "").lowercase())
            ?: "application/octet-stream"
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, mime)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }
        context.startActivity(Intent.createChooser(intent, "打开文件"))
        null
    } catch (e: ActivityNotFoundException) {
        "没有可以打开该文件的应用"
    } catch (e: Exception) {
        e.message ?: "打开文件失败"
    }
}

private fun documentIcon(name: String): ImageVector = when (name.substringAfterLast('.', "").lowercase()) {
    "jpg", "jpeg", "png", "gif", "webp", "heic" -> Icons.Filled.Description
    "xls", "xlsx", "csv" -> Icons.Filled.Description
    "pdf" -> Icons.Filled.Description
    else -> Icons.Filled.Description
}

private fun documentTint(name: String): Color = when (name.substringAfterLast('.', "").lowercase()) {
    "jpg", "jpeg", "png", "gif", "webp", "heic" -> IOS.Purple
    "xls", "xlsx", "csv" -> IOS.Green
    "pdf" -> IOS.Red
    "dwg", "dxf" -> IOS.Orange
    else -> IOS.Blue
}

private fun formatSize(bytes: Long): String = when {
    bytes >= 1024 * 1024 * 1024 -> String.format("%.1f GB", bytes / 1024.0 / 1024.0 / 1024.0)
    bytes >= 1024 * 1024 -> String.format("%.1f MB", bytes / 1024.0 / 1024.0)
    bytes >= 1024 -> String.format("%.1f KB", bytes / 1024.0)
    else -> "$bytes B"
}

private fun shortTime(value: String): String =
    value.take(16).replace('T', ' ')
