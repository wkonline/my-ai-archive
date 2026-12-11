<template>
  <div>
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-select
          v-model="contractId"
          filterable
          placeholder="选择合同"
          style="width:380px"
          @change="onContractChange"
        >
          <el-option
            v-for="c in contracts"
            :key="c.id"
            :label="`${c.contract_number} - ${c.customer_name || ''}`"
            :value="c.id"
          />
        </el-select>
        <el-button type="primary" :loading="scanning" @click="scan(false)">
          <el-icon><Refresh /></el-icon>&nbsp;检测
        </el-button>
        <el-button :disabled="!currentFolder" @click="openFolderDialog">
          <el-icon><Plus /></el-icon>&nbsp;新建文件夹
        </el-button>
        <el-button :disabled="!currentNode || currentNode.is_system" @click="openFolderRename">
          <el-icon><Edit /></el-icon>&nbsp;重命名文件夹
        </el-button>
        <el-button
          :disabled="!currentNode || currentNode.is_system"
          type="danger"
          @click="doFolderDelete"
        >
          <el-icon><Delete /></el-icon>&nbsp;删除文件夹
        </el-button>
        <span class="spacer"></span>
        <el-input
          v-model="keyword"
          placeholder="文件名搜索"
          clearable
          style="width:220px"
          @keyup.enter="onSearch"
          @clear="onSearch"
        >
          <template #append>
            <el-button @click="onSearch"><el-icon><Search /></el-icon></el-button>
          </template>
        </el-input>
      </div>
    </el-card>

    <el-row :gutter="12">
      <el-col :span="6">
        <el-card shadow="never" class="tree-card">
          <template #header>
            <span class="card-title"><el-icon><FolderOpened /></el-icon> 目录</span>
          </template>
          <el-tree
            v-if="tree.length"
            :key="treeKey"
            :data="tree"
            node-key="relative_path"
            :props="{ label: 'name', children: 'children', isLeaf: 'leaf' }"
            default-expand-all
            highlight-current
            @node-click="onFolderClick"
            @node-expand="onNodeExpand"
          >
            <template #default="{ data }">
              <span class="tree-node">
                <el-icon><Folder /></el-icon>
                <span class="tree-label">{{ data.name }}</span>
                <span v-if="data.file_count" class="tree-count">{{ data.file_count }}</span>
              </span>
            </template>
          </el-tree>
          <el-empty v-else description="暂无目录" :image-size="60" />
        </el-card>
      </el-col>

      <el-col :span="18">
        <el-card shadow="never">
          <template #header>
            <div class="file-header">
              <el-breadcrumb separator="/">
                <el-breadcrumb-item v-for="item in breadcrumb" :key="item.path">
                  <a class="crumb" @click="onBreadcrumbClick(item.path)">{{ item.name }}</a>
                </el-breadcrumb-item>
              </el-breadcrumb>
              <span class="spacer"></span>
              <el-checkbox v-model="overwrite">覆盖同名文件</el-checkbox>
              <el-upload
                :show-file-list="false"
                :http-request="handleUpload"
                :multiple="true"
                :disabled="uploading || !currentFolder"
              >
                <el-button type="primary" :loading="uploading">
                  <el-icon><Upload /></el-icon>&nbsp;上传到当前文件夹
                </el-button>
              </el-upload>
            </div>
          </template>

          <el-table :data="documents" stripe border v-loading="loading">
            <el-table-column prop="filename" label="文件名" min-width="240" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="file-name"><el-icon><Document /></el-icon>{{ row.filename }}</span>
              </template>
            </el-table-column>
            <el-table-column label="大小" width="100" align="right">
              <template #default="{ row }">{{ formatSize(row.size) }}</template>
            </el-table-column>
            <el-table-column label="修改时间" width="160">
              <template #default="{ row }">{{ formatTime(row.mtime) }}</template>
            </el-table-column>
            <el-table-column label="来源" width="100" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="row.source === 'web' ? 'success' : 'info'">
                  {{ row.source === 'web' ? '网站上传' : '扫描发现' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.missing" size="small" type="danger">已删除</el-tag>
                <span v-else class="ok-text">正常</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="210" fixed="right">
              <template #default="{ row }">
                <el-button class="op-btn" size="small" @click="download(row)">
                  <el-icon><Download /></el-icon>&nbsp;下载
                </el-button>
                <el-button class="op-btn" size="small" @click="openRename(row)">
                  <el-icon><Edit /></el-icon>&nbsp;改名
                </el-button>
                <el-button class="op-btn" size="small" type="danger" @click="doDelete(row)">
                  <el-icon><Delete /></el-icon>&nbsp;删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-empty
            v-if="!loading && !documents.length"
            description="当前文件夹没有文件"
            :image-size="70"
          />
        </el-card>
      </el-col>
    </el-row>

    <el-dialog v-model="folderDialog" title="新建文件夹" width="420px">
      <el-input v-model="folderName" placeholder="文件夹名称" @keyup.enter="createFolder" />
      <template #footer>
        <el-button @click="folderDialog = false">取消</el-button>
        <el-button type="primary" @click="createFolder">创建</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="renameDialog"
      :title="renameKind === 'folder' ? '重命名文件夹' : '重命名文件'"
      width="420px"
    >
      <el-input v-model="renameName" placeholder="新文件名" @keyup.enter="doRename" />
      <template #footer>
        <el-button @click="renameDialog = false">取消</el-button>
        <el-button type="primary" @click="doRename">确定</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Folder, FolderOpened, Document, Upload, Plus, Search, Refresh,
  Download, Edit, Delete,
} from '@element-plus/icons-vue'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'

const contracts = ref([])
const contractId = ref(null)
const tree = ref([])
const treeKey = ref(0)
const currentNode = ref(null)
const currentFolder = ref('')
const documents = ref([])
const loading = ref(false)
const scanning = ref(false)
const uploading = ref(false)
const keyword = ref('')
const overwrite = ref(false)
const folderDialog = ref(false)
const folderName = ref('')
const renameDialog = ref(false)
const renameTarget = ref(null)
const renameKind = ref('file')
const renameName = ref('')

const breadcrumb = computed(() => {
  const parts = currentFolder.value.split('/').filter(Boolean)
  const items = []
  let path = ''
  for (const part of parts) {
    path = path ? `${path}/${part}` : part
    items.push({ name: part, path })
  }
  return items
})

const fetchContracts = async () => {
  const data = await request.get('/project-folder/contracts/')
  contracts.value = data.results || data
}

const fetchRootWithChildren = async () => {
  const main = await request.get('/project-folder/root/', {
    params: { contract: contractId.value },
  })
  if (!main) return null
  const children = await request.get('/project-folder/children/', {
    params: { contract: contractId.value, folder: main.relative_path },
  })
  return { ...main, children }
}

const ensureChildren = async (node) => {
  const data = node.data
  if (data.leaf) return
  if (Array.isArray(data.children) && data.children.length) {
    node.expand?.()
    return
  }
  try {
    const children = await request.get('/project-folder/children/', {
      params: { contract: contractId.value, folder: data.relative_path },
    })
    data.children = children
    data.leaf = children.length === 0
    if (!data.leaf) node.expand?.()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '加载目录失败')
  }
}

const onNodeExpand = (node) => ensureChildren(node)

const refreshTree = async () => {
  treeKey.value++
  if (!contractId.value) {
    tree.value = []
    return
  }
  const root = await fetchRootWithChildren()
  tree.value = root ? [root] : []
  await fetchDocuments()
}

const fetchDocuments = async () => {
  if (!contractId.value || !currentFolder.value) {
    documents.value = []
    return
  }
  loading.value = true
  try {
    const data = await request.get('/project-document/', {
      params: {
        contract: contractId.value,
        folder: currentFolder.value,
        keyword: keyword.value || undefined,
      },
    })
    documents.value = data.results || data
  } finally {
    loading.value = false
  }
}

const scan = async (silent = false) => {
  if (!contractId.value) return
  scanning.value = true
  try {
    const data = await request.post(
      '/project-document/scan/',
      { contract: contractId.value },
      { timeout: 120000, silent },
    )
    if (!silent) {
      const s = data.stats || {}
      if (s.root_exists === false) {
        ElMessage.error('共享目录不可访问，请检查 NAS 挂载路径和容器权限')
        return
      }
      const unmatched = data.unmatched || []
      const msg = `检测完成：目录 ${s.folders || 0}，文件 ${s.documents || 0}，缺失 ${s.missing || 0}`
      if (unmatched.length) {
        ElMessage.warning(`${msg}；未匹配目录 ${unmatched.length} 个`)
      } else {
        ElMessage.success(msg)
      }
    }
  } catch (e) {
    if (!silent) ElMessage.error(e?.response?.data?.detail || '检测失败')
  } finally {
    scanning.value = false
  }
}

const loadContract = async () => {
  currentFolder.value = ''
  documents.value = []
  currentNode.value = null
  tree.value = []
  treeKey.value++
  await scan(true)
  const root = await fetchRootWithChildren()
  if (root) {
    tree.value = [root]
    currentNode.value = root
    currentFolder.value = root.relative_path
    await fetchDocuments()
  }
}

const onContractChange = () => loadContract()

const onFolderClick = (node) => {
  currentNode.value = node.data
  currentFolder.value = node.data.relative_path
  ensureChildren(node)
  fetchDocuments()
}

const onBreadcrumbClick = (path) => {
  currentNode.value = null
  currentFolder.value = path
  fetchDocuments()
}

const onSearch = () => fetchDocuments()

const handleUpload = async ({ file }) => {
  if (!requirePerm('project_file_upload', '上传文件')) return
  if (!contractId.value || !currentFolder.value) {
    ElMessage.warning('请先选择合同和文件夹')
    return
  }
  const fd = new FormData()
  fd.append('file', file)
  fd.append('contract', String(contractId.value))
  fd.append('folder', currentFolder.value)
  if (overwrite.value) fd.append('overwrite', '1')
  uploading.value = true
  try {
    await request.post('/project-document/upload/', fd, { timeout: 120000 })
    ElMessage.success(`上传成功：${file.name}`)
    await refreshTree()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '上传失败')
  } finally {
    uploading.value = false
  }
}

const openFolderDialog = () => {
  if (!requirePerm('project_file_upload', '新建文件夹')) return
  folderName.value = ''
  folderDialog.value = true
}

const createFolder = async () => {
  if (!folderName.value.trim()) {
    ElMessage.warning('请输入文件夹名称')
    return
  }
  try {
    await request.post('/project-folder/', {
      contract: contractId.value,
      parent: currentFolder.value,
      name: folderName.value.trim(),
    })
    ElMessage.success('新建成功')
    folderDialog.value = false
    await refreshTree()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '新建失败')
  }
}

const openRename = (row) => {
  if (!requirePerm('project_file_edit', '重命名')) return
  renameKind.value = 'file'
  renameTarget.value = row
  renameName.value = row.filename
  renameDialog.value = true
}

const openFolderRename = () => {
  if (!requirePerm('project_file_edit', '重命名文件夹')) return
  if (!currentNode.value || currentNode.value.is_system) return
  renameKind.value = 'folder'
  renameTarget.value = currentNode.value
  renameName.value = currentNode.value.name
  renameDialog.value = true
}

const doRename = async () => {
  if (!renameName.value.trim()) {
    ElMessage.warning('请输入新名称')
    return
  }
  const endpoint = renameKind.value === 'folder' ? 'project-folder' : 'project-document'
  const oldPath = renameTarget.value.relative_path
  try {
    const data = await request.patch(
      `/${endpoint}/${renameTarget.value.id}/`,
      { name: renameName.value.trim() },
    )
    ElMessage.success('重命名成功')
    renameDialog.value = false
    if (renameKind.value === 'folder' && currentFolder.value === oldPath) {
      currentFolder.value = data.relative_path
      currentNode.value = data
    }
    await refreshTree()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '重命名失败')
  }
}

const doFolderDelete = async () => {
  if (!requirePerm('project_file_delete', '删除文件夹')) return
  if (!currentNode.value || currentNode.value.is_system) return
  try {
    await ElMessageBox.confirm(
      `确定删除文件夹「${currentNode.value.name}」吗？共享目录里的文件夹也会被删除。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    const parent = currentNode.value.parent_path || ''
    await request.delete(`/project-folder/${currentNode.value.id}/`)
    ElMessage.success('删除成功')
    currentFolder.value = parent
    currentNode.value = null
    await refreshTree()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

const doDelete = async (row) => {
  if (!requirePerm('project_file_delete', '删除文件')) return
  try {
    await ElMessageBox.confirm(
      `确定删除「${row.filename}」吗？共享目录里的文件也会被删除。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    await request.delete(`/project-document/${row.id}/`)
    ElMessage.success('删除成功')
    await refreshTree()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

const download = async (row) => {
  if (!requirePerm('project_file_download', '下载')) return
  try {
    const blob = await request.get(`/project-document/${row.id}/download/`, {
      responseType: 'blob',
      timeout: 120000,
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = row.filename
    a.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '下载失败')
  }
}

const formatSize = (size) => {
  if (size === null || size === undefined) return '-'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(1)} MB`
}

const formatTime = (value) => {
  if (!value) return '-'
  const d = new Date(value)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ` +
    `${pad(d.getHours())}:${pad(d.getMinutes())}`
}

onMounted(async () => {
  await fetchContracts()
  if (contracts.value.length) {
    contractId.value = contracts.value[0].id
    await loadContract()
  }
})
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.spacer { flex: 1; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.tree-card { min-height: 520px; }
.tree-node { display: inline-flex; align-items: center; gap: 4px; max-width: 100%; }
.tree-label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tree-count { margin-left: 6px; font-size: 12px; color: var(--text-muted, #909399); }
.file-header { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.crumb { cursor: pointer; color: var(--el-color-primary); }
.file-name { display: inline-flex; align-items: center; gap: 4px; }
.ok-text { color: var(--el-color-success); }
.op-btn { padding: 4px 6px; }
</style>
