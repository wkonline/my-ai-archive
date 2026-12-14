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
        <el-button :disabled="!currentFolder" @click="openFolderDialog()">
          <el-icon><Plus /></el-icon>&nbsp;新建文件夹
        </el-button>
        <el-button :disabled="!currentNode || currentNode.is_system" @click="openFolderRename()">
          <el-icon><Edit /></el-icon>&nbsp;重命名文件夹
        </el-button>
        <el-button
          :disabled="!currentNode || currentNode.is_system"
          type="danger"
          @click="doFolderDelete()"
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
        <el-card
          shadow="never"
          class="tree-card"
          @contextmenu.prevent.stop="openContextMenu($event, 'blank')"
        >
          <template #header>
            <span class="card-title"><el-icon><FolderOpened /></el-icon> 目录</span>
          </template>
          <el-tree
            ref="treeRef"
            v-if="tree.length"
            :key="treeKey"
            :data="tree"
            node-key="relative_path"
            :props="{ label: 'name', children: 'children' }"
            :expand-on-click-node="true"
            highlight-current
            @node-click="onFolderClick"
          >
            <template #default="{ data }">
              <span
                class="tree-node"
                @contextmenu.prevent.stop="openContextMenu($event, 'folder', data)"
              >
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
        <el-card
          shadow="never"
          @contextmenu.prevent.stop="openContextMenu($event, 'blank')"
        >
          <template #header>
            <div class="file-header">
              <el-button
                class="up-btn"
                text
                size="small"
                :disabled="!parentFolder"
                title="上一层"
                @click="goUp"
              >
                <el-icon><ArrowLeft /></el-icon>
              </el-button>
              <el-breadcrumb separator="/">
                <el-breadcrumb-item v-for="item in breadcrumb" :key="item.path">
                  <a class="crumb" :title="item.path" @click="onBreadcrumbClick(item.path)">{{ item.name }}</a>
                </el-breadcrumb-item>
              </el-breadcrumb>
              <span class="spacer"></span>
              <el-checkbox v-model="overwrite">覆盖同名文件</el-checkbox>
            </div>
          </template>

          <div
            v-if="currentSubfolders.length || documents.length"
            v-loading="loading"
            class="file-grid"
          >
            <div
              v-for="folder in currentSubfolders"
              :key="folder.relative_path"
              class="grid-item"
              :title="folder.name"
              @click="enterFolder(folder)"
              @contextmenu.prevent.stop="openContextMenu($event, 'folder', folder)"
            >
              <el-icon class="grid-icon folder-icon"><Folder /></el-icon>
              <span class="grid-name">{{ folder.name }}</span>
            </div>
            <div
              v-for="doc in documents"
              :key="doc.id"
              class="grid-item"
              :class="{ selected: selectedDoc && selectedDoc.id === doc.id, missing: doc.missing }"
              :title="`${doc.filename}\n${formatSize(doc.size)} · ${formatTime(doc.mtime)}`"
              @click="selectedDoc = doc"
              @dblclick="download(doc)"
              @contextmenu.prevent.stop="openContextMenu($event, 'file', doc)"
            >
              <el-icon class="grid-icon" :style="{ color: fileColor(doc.filename) }">
                <Picture v-if="fileKind(doc.filename) === 'image'" />
                <VideoCamera v-else-if="fileKind(doc.filename) === 'video'" />
                <Headset v-else-if="fileKind(doc.filename) === 'audio'" />
                <Files v-else-if="fileKind(doc.filename) === 'archive'" />
                <Grid v-else-if="fileKind(doc.filename) === 'excel'" />
                <Document v-else />
              </el-icon>
              <span class="grid-name">{{ doc.filename }}</span>
            </div>
          </div>
          <el-empty
            v-if="!loading && !currentSubfolders.length && !documents.length"
            description="当前文件夹没有内容"
            :image-size="70"
          />
        </el-card>
      </el-col>
    </el-row>

    <input ref="fileInput" type="file" multiple style="display:none" @change="onFilePicked" />

    <div
      v-if="ctx.visible"
      class="ctx-menu"
      :style="{ left: ctx.x + 'px', top: ctx.y + 'px' }"
      @click.stop
      @contextmenu.prevent.stop
    >
      <template v-if="ctx.type === 'folder'">
        <div class="ctx-item" @click="ctxNewSubfolder">
          <el-icon><Plus /></el-icon>新建子文件夹
        </div>
        <div class="ctx-item" @click="ctxUploadHere">
          <el-icon><Upload /></el-icon>上传到此目录
        </div>
        <div
          class="ctx-item"
          :class="{ disabled: ctxFolderSystem }"
          @click="ctxRenameFolder"
        >
          <el-icon><Edit /></el-icon>重命名文件夹
        </div>
        <div
          class="ctx-item danger"
          :class="{ disabled: ctxFolderSystem }"
          @click="ctxDeleteFolder"
        >
          <el-icon><Delete /></el-icon>删除文件夹
        </div>
        <div class="ctx-divider"></div>
        <div class="ctx-item" @click="ctxRefresh">
          <el-icon><Refresh /></el-icon>刷新
        </div>
      </template>
      <template v-else-if="ctx.type === 'file'">
        <div class="ctx-item" @click="ctxDownload">
          <el-icon><Download /></el-icon>下载
        </div>
        <div class="ctx-item" @click="ctxRenameFile">
          <el-icon><Edit /></el-icon>重命名
        </div>
        <div class="ctx-item danger" @click="ctxDeleteFile">
          <el-icon><Delete /></el-icon>删除
        </div>
      </template>
      <template v-else>
        <div class="ctx-item" @click="ctxRefresh">
          <el-icon><Refresh /></el-icon>刷新
        </div>
        <div class="ctx-item" @click="ctxUploadCurrent">
          <el-icon><Upload /></el-icon>上传到当前目录
        </div>
        <div class="ctx-item" @click="ctxNewFolderCurrent">
          <el-icon><Plus /></el-icon>新建文件夹
        </div>
      </template>
    </div>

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
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Folder, FolderOpened, Document, Upload, Plus, Search, Refresh,
  Download, Edit, Delete, Picture, VideoCamera, Headset, Files, Grid, ArrowLeft,
} from '@element-plus/icons-vue'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'

const contracts = ref([])
const contractId = ref(null)
const tree = ref([])
const treeKey = ref(0)
const treeRef = ref(null)
const currentNode = ref(null)
const currentFolder = ref('')
const documents = ref([])
const selectedDoc = ref(null)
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
const fileInput = ref(null)
const folderParent = ref('')
const pendingUploadFolder = ref('')
const ctx = ref({ visible: false, x: 0, y: 0, type: '', target: null })
const route = useRoute()

const breadcrumb = computed(() => {
  const parts = currentFolder.value.split('/').filter(Boolean)
  const items = []
  let path = ''
  for (const part of parts) {
    path = path ? `${path}/${part}` : part
    items.push({ name: part, path })
  }
  if (items.length <= 3) return items
  return [items[0], { name: '…', path: items[items.length - 3].path }, ...items.slice(-2)]
})

const fetchContracts = async () => {
  const data = await request.get('/project-folder/contracts/')
  contracts.value = data.results || data
}

const fetchTree = async () => {
  const data = await request.get('/project-folder/tree/', {
    params: { contract: contractId.value },
  })
  return data || []
}

const findFolder = (nodes, path) => {
  for (const node of nodes) {
    if (node.relative_path === path) return node
    if (path.startsWith(node.relative_path + '/')) {
      const found = findFolder(node.children || [], path)
      if (found) return found
    }
  }
  return null
}

const currentSubfolders = computed(
  () => findFolder(tree.value, currentFolder.value)?.children || [],
)

const enterFolder = (folder) => {
  currentNode.value = folder
  if (currentFolder.value === folder.relative_path) return
  currentFolder.value = folder.relative_path
  fetchDocuments()
  nextTick(() => {
    const node = treeRef.value?.getNode(folder.relative_path)
    if (!node) return
    let parent = node.parent
    while (parent) {
      parent.expand()
      parent = parent.parent
    }
    treeRef.value?.setCurrentKey(folder.relative_path)
  })
}

const rootPath = computed(() => tree.value[0]?.relative_path || '')

const parentFolder = computed(() => {
  if (!currentFolder.value || currentFolder.value === rootPath.value) return ''
  const parts = currentFolder.value.split('/').filter(Boolean)
  return parts.length > 1 ? parts.slice(0, -1).join('/') : ''
})

const goUp = () => {
  if (!parentFolder.value) return
  const folder = findFolder(tree.value, parentFolder.value)
  if (folder) {
    enterFolder(folder)
    return
  }
  currentNode.value = null
  currentFolder.value = parentFolder.value
  fetchDocuments()
}

const refreshTree = async () => {
  treeKey.value++
  if (!contractId.value) {
    tree.value = []
    return
  }
  tree.value = await fetchTree()
  currentNode.value = findFolder(tree.value, currentFolder.value)
  nextTick(() => {
    const path = currentFolder.value
    const node = path ? treeRef.value?.getNode(path) : null
    if (!node) return
    let parent = node.parent
    while (parent) {
      parent.expand()
      parent = parent.parent
    }
    treeRef.value?.setCurrentKey(path)
  })
  await fetchDocuments()
}

const fetchDocuments = async () => {
  if (!contractId.value || !currentFolder.value) {
    documents.value = []
    return
  }
  selectedDoc.value = null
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
      { timeout: 600000, silent },
    )
    if (!silent) {
      const s = data.stats || {}
      if (s.root_exists === false) {
        ElMessage.error('共享目录不可访问，请检查 NAS 挂载路径和容器权限')
        return
      }
      const unmatched = data.unmatched || []
      const msg = `检测完成：目录 ${s.folders || 0}，文件 ${s.documents || 0}，更新 ${s.updated || 0}，缺失 ${s.missing || 0}`
      if (unmatched.length) {
        ElMessage.warning(`${msg}；未匹配目录 ${unmatched.length} 个`)
      } else {
        ElMessage.success(msg)
      }
    }
    if (contractId.value) await refreshTree()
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
  if (!contractId.value) return
  tree.value = await fetchTree()
  const main = tree.value[0]
  if (main) {
    currentNode.value = main
    currentFolder.value = main.relative_path
    nextTick(() => {
      treeRef.value?.setCurrentKey(main.relative_path)
      treeRef.value?.getNode(main.relative_path)?.expand()
    })
    await fetchDocuments()
  }
}

const onContractChange = () => loadContract()

const onFolderClick = (data) => enterFolder(data)

const onBreadcrumbClick = (path) => {
  const folder = findFolder(tree.value, path)
  if (folder) {
    enterFolder(folder)
    return
  }
  currentNode.value = null
  currentFolder.value = path
  fetchDocuments()
}

const onSearch = () => fetchDocuments()

const openContextMenu = (event, type, target = null) => {
  event.preventDefault()
  event.stopPropagation()
  const width = 200
  const height = type === 'folder' ? 250 : 140
  ctx.value = {
    visible: true,
    x: Math.max(4, Math.min(event.clientX, window.innerWidth - width)),
    y: Math.max(4, Math.min(event.clientY, window.innerHeight - height)),
    type,
    target,
  }
}

const closeContextMenu = () => {
  ctx.value.visible = false
}

const ctxAction = (fn) => {
  closeContextMenu()
  fn()
}

const onGlobalKeydown = (event) => {
  if (event.key === 'Escape') closeContextMenu()
}

const ctxFolderSystem = computed(() => !!ctx.value.target?.is_system)

const ctxNewSubfolder = () => {
  const target = ctx.value.target
  ctxAction(() => openFolderDialog(target.relative_path))
}

const ctxUploadHere = () => {
  const target = ctx.value.target
  ctxAction(() => pickFiles(target.relative_path))
}

const ctxRenameFolder = () => {
  const target = ctx.value.target
  ctxAction(() => openFolderRename(target))
}

const ctxDeleteFolder = () => {
  const target = ctx.value.target
  ctxAction(() => doFolderDelete(target))
}

const ctxRefresh = () => ctxAction(() => refreshTree())

const ctxDownload = () => {
  const target = ctx.value.target
  ctxAction(() => download(target))
}

const ctxRenameFile = () => {
  const target = ctx.value.target
  ctxAction(() => openRename(target))
}

const ctxDeleteFile = () => {
  const target = ctx.value.target
  ctxAction(() => doDelete(target))
}

const ctxUploadCurrent = () => {
  const folder = currentFolder.value
  ctxAction(() => pickFiles(folder))
}

const ctxNewFolderCurrent = () => {
  const folder = currentFolder.value
  ctxAction(() => openFolderDialog(folder))
}

const uploadOne = async (file, folder) => {
  const fd = new FormData()
  fd.append('file', file)
  fd.append('contract', String(contractId.value))
  fd.append('folder', folder)
  if (overwrite.value) fd.append('overwrite', '1')
  await request.post('/project-document/upload/', fd, { timeout: 120000 })
}

const pickFiles = (folder) => {
  if (!requirePerm('project_file_upload', '上传文件')) return
  if (!contractId.value || !folder) {
    ElMessage.warning('请先选择合同和文件夹')
    return
  }
  pendingUploadFolder.value = folder
  fileInput.value?.click()
}

const onFilePicked = async (event) => {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  const folder = pendingUploadFolder.value
  if (!files.length || !folder) return
  uploading.value = true
  try {
    for (const file of files) {
      try {
        await uploadOne(file, folder)
        ElMessage.success(`上传成功：${file.name}`)
      } catch (e) {
        ElMessage.error(`${file.name}：${e?.response?.data?.detail || '上传失败'}`)
      }
    }
    currentFolder.value = folder
    currentNode.value = null
    await refreshTree()
  } finally {
    uploading.value = false
  }
}

const openFolderDialog = (parent = currentFolder.value) => {
  if (!requirePerm('project_file_upload', '新建文件夹')) return
  folderParent.value = parent || ''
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
      parent: folderParent.value,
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

const openFolderRename = (target = currentNode.value) => {
  if (!requirePerm('project_file_edit', '重命名文件夹')) return
  if (!target || target.is_system) return
  renameKind.value = 'folder'
  renameTarget.value = target
  renameName.value = target.name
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
    if (renameKind.value === 'folder') {
      if (currentFolder.value === oldPath) {
        currentFolder.value = data.relative_path
        currentNode.value = data
      } else if (currentFolder.value.startsWith(oldPath + '/')) {
        currentFolder.value = data.relative_path + currentFolder.value.slice(oldPath.length)
        currentNode.value = null
      }
    }
    await refreshTree()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '重命名失败')
  }
}

const doFolderDelete = async (target = currentNode.value) => {
  if (!requirePerm('project_file_delete', '删除文件夹')) return
  if (!target || target.is_system) return
  try {
    await ElMessageBox.confirm(
      `确定删除文件夹「${target.name}」吗？共享目录里的文件夹也会被删除。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  try {
    const parent = target.parent_path || ''
    const isCurrent = currentFolder.value === target.relative_path ||
      currentFolder.value.startsWith(target.relative_path + '/')
    await request.delete(`/project-folder/${target.id}/`)
    ElMessage.success('删除成功')
    if (isCurrent) {
      currentFolder.value = parent
      currentNode.value = null
    }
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

const fileExt = (name) => {
  const parts = String(name || '').toLowerCase().split('.')
  return parts.length > 1 ? parts.pop() : ''
}

const fileKind = (name) => {
  const ext = fileExt(name)
  if (['xls', 'xlsx', 'csv'].includes(ext)) return 'excel'
  if (ext === 'pdf') return 'pdf'
  if (['doc', 'docx'].includes(ext)) return 'word'
  if (['ppt', 'pptx'].includes(ext)) return 'ppt'
  if (['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg'].includes(ext)) return 'image'
  if (['mp4', 'avi', 'mov', 'mkv', 'wmv'].includes(ext)) return 'video'
  if (['mp3', 'wav', 'flac', 'aac'].includes(ext)) return 'audio'
  if (['zip', 'rar', '7z', 'tar', 'gz'].includes(ext)) return 'archive'
  if (['dwg', 'dxf', 'sldprt', 'sldasm', 'step', 'stp', 'igs', 'iges'].includes(ext)) return 'cad'
  return 'other'
}

const fileColor = (name) => ({
  excel: '#1d6f42',
  pdf: '#d93025',
  word: '#2b579a',
  ppt: '#d24726',
  image: '#7b61ff',
  video: '#c2185b',
  audio: '#00897b',
  archive: '#b26a00',
  cad: '#1565c0',
  other: '#909399',
}[fileKind(name)] || '#909399')

onMounted(async () => {
  document.addEventListener('click', closeContextMenu)
  document.addEventListener('contextmenu', closeContextMenu)
  document.addEventListener('keydown', onGlobalKeydown)
  window.addEventListener('scroll', closeContextMenu, true)
  window.addEventListener('resize', closeContextMenu)
  await fetchContracts()
  if (contracts.value.length) {
    const requested = Number(route.query.contract)
    const target = contracts.value.find(item => item.id === requested)
    contractId.value = target ? target.id : contracts.value[0].id
    await loadContract()
  }
})

onBeforeUnmount(() => {
  document.removeEventListener('click', closeContextMenu)
  document.removeEventListener('contextmenu', closeContextMenu)
  document.removeEventListener('keydown', onGlobalKeydown)
  window.removeEventListener('scroll', closeContextMenu, true)
  window.removeEventListener('resize', closeContextMenu)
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
.file-header :deep(.el-breadcrumb) {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  overflow: hidden;
  font-size: 13px;
  white-space: nowrap;
}
.file-header :deep(.el-breadcrumb::before),
.file-header :deep(.el-breadcrumb::after) { display: none; }
.file-header :deep(.el-breadcrumb__item) {
  float: none;
  flex: 0 0 auto;
  white-space: nowrap;
}
.up-btn { padding: 2px 4px; }
.crumb {
  display: inline-block;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: bottom;
  cursor: pointer;
  color: var(--el-color-primary);
}
.file-header :deep(.el-breadcrumb__item:last-child .crumb) { max-width: 260px; }
.file-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 2px 16px;
  align-content: start;
}
.grid-item {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 5px 8px;
  border-radius: 4px;
  cursor: pointer;
}
.grid-item:hover { background: var(--el-fill-color-light, #f5f7fa); }
.grid-item.selected { background: var(--el-color-primary-light-9, #ecf5ff); }
.grid-item.missing .grid-name { color: var(--el-text-color-disabled, #c0c4cc); text-decoration: line-through; }
.grid-icon { flex: none; font-size: 18px; }
.folder-icon { color: #f5c542; }
.grid-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ctx-menu {
  position: fixed;
  z-index: 3000;
  min-width: 170px;
  padding: 4px;
  background: var(--el-bg-color-overlay, #fff);
  border: 1px solid var(--el-border-color-light, #e4e7ed);
  border-radius: 6px;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.14);
}
.ctx-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 10px;
  font-size: 13px;
  color: var(--text-main, #303133);
  border-radius: 4px;
  cursor: pointer;
  white-space: nowrap;
}
.ctx-item:hover { background: var(--el-fill-color-light, #f5f7fa); }
.ctx-item.danger { color: var(--el-color-danger, #f56c6c); }
.ctx-item.disabled { color: var(--el-text-color-disabled, #c0c4cc); cursor: not-allowed; }
.ctx-item.disabled:hover { background: transparent; }
.ctx-divider { height: 1px; margin: 4px 0; background: var(--el-border-color-lighter, #ebeef5); }
</style>
