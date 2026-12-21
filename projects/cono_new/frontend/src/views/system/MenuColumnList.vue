<template>
  <div>
    <el-card shadow="never">
      <template #header>
        <div class="card-head">
          <span class="card-title">栏目管理</span>
          <el-button :loading="loading" @click="load">刷新</el-button>
        </div>
      </template>

      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="可修改各级栏目名称、同级顺序和是否显示；栏目路径与权限保持不变，改名不会影响角色授权。"
        class="tip"
      />

      <el-table
        :data="treeRows"
        row-key="id"
        :tree-props="{ children: 'children' }"
        default-expand-all
        border
        v-loading="loading"
        class="column-table"
      >
        <el-table-column label="栏目名称" min-width="260">
          <template #default="{ row }">
            <el-input
              v-model="row.title"
              size="small"
              maxlength="50"
              @change="saveTitle(row)"
              @keyup.enter="saveTitle(row)"
            />
          </template>
        </el-table-column>
        <el-table-column prop="path" label="路径" min-width="190" />
        <el-table-column label="类型" width="90" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="row.children?.length ? 'warning' : 'info'" effect="plain">
              {{ row.children?.length ? '分组' : '页面' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="同级排序" width="180" align="center">
          <template #default="{ row }">
            <el-button-group>
              <el-button size="small" :disabled="isFirst(row)" @click="move(row, -1)">上移</el-button>
              <el-button size="small" :disabled="isLast(row)" @click="move(row, 1)">下移</el-button>
            </el-button-group>
          </template>
        </el-table-column>
        <el-table-column label="显示" width="90" align="center">
          <template #default="{ row }">
            <el-switch v-model="row.is_visible" @change="saveVisible(row)" />
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../../api/request'
import { useMenuColumnsStore } from '../../stores/menuColumns'

const menuColumnsStore = useMenuColumnsStore()
const rows = ref([])
const loading = ref(false)

const sortedChildren = (parentPath) => rows.value
  .filter(row => row.parent_path === parentPath)
  .sort((a, b) => (a.sort ?? 0) - (b.sort ?? 0) || a.id - b.id)

const treeRows = computed(() => {
  const build = (parentPath) => sortedChildren(parentPath).map(row => {
    const children = build(row.path)
    return {
      ...row,
      _originalTitle: row.title,
      children: children.length ? children : undefined,
    }
  })
  return build('')
})

const load = async () => {
  loading.value = true
  try {
    const data = await request.get('/menu-columns/')
    rows.value = Array.isArray(data) ? data : (data.results || [])
  } finally {
    loading.value = false
  }
}

const refreshSidebar = () => {
  menuColumnsStore.load(true).catch(() => { /* 侧边栏下次刷新时会再取 */ })
}

const saveTitle = async (row) => {
  const title = (row.title || '').trim()
  if (!title) {
    ElMessage.warning('栏目名称不能为空')
    row.title = row._originalTitle
    return
  }
  if (title === row._originalTitle) return
  try {
    await request.patch(`/menu-columns/${row.id}/`, { title })
    const target = rows.value.find(item => item.id === row.id)
    if (target) target.title = title
    row._originalTitle = title
    refreshSidebar()
  } catch {
    row.title = row._originalTitle
    ElMessage.error('栏目名称保存失败，请重试')
  }
}

const saveVisible = async (row) => {
  try {
    await request.patch(`/menu-columns/${row.id}/`, {
      is_visible: row.is_visible,
    })
    const target = rows.value.find(item => item.id === row.id)
    if (target) target.is_visible = row.is_visible
    refreshSidebar()
  } catch {
    row.is_visible = !row.is_visible
    ElMessage.error('显示状态保存失败，请重试')
  }
}

const isFirst = (row) => sortedChildren(row.parent_path)[0]?.id === row.id
const isLast = (row) => {
  const siblings = sortedChildren(row.parent_path)
  return siblings[siblings.length - 1]?.id === row.id
}

const move = async (row, delta) => {
  const siblings = sortedChildren(row.parent_path)
  const index = siblings.findIndex(item => item.id === row.id)
  const target = index + delta
  if (index < 0 || target < 0 || target >= siblings.length) return
  const ordered = [...siblings]
  ;[ordered[index], ordered[target]] = [ordered[target], ordered[index]]
  try {
    await request.post('/menu-columns/reorder/', {
      parent_path: row.parent_path,
      ids: ordered.map(item => item.id),
    })
    await load()
    refreshSidebar()
  } catch {
    ElMessage.error('排序保存失败，请刷新后重试')
  }
}

onMounted(load)
</script>

<style scoped>
.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.card-title { font-size: 16px; font-weight: 600; color: #303133; }
.tip { margin-bottom: 14px; }
.column-table :deep(.el-input) { width: 100%; }
</style>
