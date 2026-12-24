<template>
  <div>
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button :loading="loading" @click="fetchCatalog">
          <el-icon><Refresh /></el-icon>&nbsp;刷新接口
        </el-button>
        <span class="summary">共 {{ filtered.length }} 个接口 · {{ moduleCount }} 个模块</span>
        <span class="spacer"></span>
        <el-input
          v-model="search"
          placeholder="搜索路径、名称、权限码..."
          clearable
          style="width:280px"
          @input="page = 1"
        >
          <template #append>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><Connection /></el-icon> 接口目录</span>
      </template>

      <el-table :data="paged" stripe border v-loading="loading" max-height="620">
        <el-table-column label="方法" width="86" align="center">
          <template #default="{ row }">
            <el-tag :type="methodType(row.method)" effect="dark">{{ row.method }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="接口路径" min-width="300">
          <template #default="{ row }">
            <div class="path-cell">
              <span class="mono">{{ row.path }}</span>
              <el-button link type="primary" @click="copyText(row.path)">
                <el-icon><CopyDocument /></el-icon>
              </el-button>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="接口名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="module" label="模块" width="120" show-overflow-tooltip />
        <el-table-column label="权限码" min-width="190">
          <template #default="{ row }">
            <template v-if="row.permissions && row.permissions.length">
              <el-tag
                v-for="code in row.permissions"
                :key="code"
                size="small"
                type="info"
                class="perm-tag"
              >{{ code }}</el-tag>
            </template>
            <span v-else class="muted">{{ row.auth_required ? '登录即可' : '公开接口' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="鉴权" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.auth_required ? 'success' : 'info'" effect="plain">
              {{ row.auth_required ? '登录' : '公开' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="说明" min-width="220" show-overflow-tooltip />
        <el-table-column label="操作" width="76" align="center" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-row">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="filtered.length"
          layout="total, prev, pager, next"
        />
      </div>
    </el-card>

    <el-dialog v-model="detailVisible" title="接口详情" width="620px">
      <el-descriptions v-if="selected" :column="1" border>
        <el-descriptions-item label="请求方法">
          <el-tag :type="methodType(selected.method)" effect="dark">{{ selected.method }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="接口路径">
          <div class="path-cell">
            <span class="mono">{{ selected.path }}</span>
            <el-button link type="primary" @click="copyText(selected.path)">
              <el-icon><CopyDocument /></el-icon>
            </el-button>
          </div>
        </el-descriptions-item>
        <el-descriptions-item label="接口名称">{{ selected.name || '-' }}</el-descriptions-item>
        <el-descriptions-item label="所属模块">{{ selected.module || '-' }}</el-descriptions-item>
        <el-descriptions-item label="权限码">
          <template v-if="selected.permissions && selected.permissions.length">
            <el-tag
              v-for="code in selected.permissions"
              :key="code"
              size="small"
              type="info"
              class="perm-tag"
            >{{ code }}</el-tag>
          </template>
          <span v-else class="muted">{{ selected.auth_required ? '登录即可' : '公开接口' }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="鉴权方式">
          {{ selected.auth_required ? '需要登录' : '公开接口' }}
        </el-descriptions-item>
        <el-descriptions-item label="来源">{{ selected.source || '-' }}</el-descriptions-item>
        <el-descriptions-item label="接口说明">{{ selected.description || '暂无说明' }}</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button type="primary" @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Connection, CopyDocument, Refresh, Search } from '@element-plus/icons-vue'
import request from '../../api/request'

const catalog = ref([])
const loading = ref(false)
const search = ref('')
const page = ref(1)
const pageSize = 50
const detailVisible = ref(false)
const selected = ref(null)

const filtered = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  if (!keyword) return catalog.value
  return catalog.value.filter(item => {
    const permissions = (item.permissions || []).join(' ')
    return [item.method, item.path, item.name, item.module, item.description, permissions]
      .join(' ')
      .toLowerCase()
      .includes(keyword)
  })
})

const paged = computed(() => {
  const start = (page.value - 1) * pageSize
  return filtered.value.slice(start, start + pageSize)
})

const moduleCount = computed(() => new Set(catalog.value.map(item => item.module)).size)

const fetchCatalog = async () => {
  loading.value = true
  try {
    const data = await request.get('/api-credential/catalog/')
    catalog.value = data.items || []
  } finally {
    loading.value = false
  }
}

const openDetail = (row) => {
  selected.value = row
  detailVisible.value = true
}

const methodType = (method) => ({
  GET: 'success',
  POST: 'primary',
  PUT: 'warning',
  PATCH: 'warning',
  DELETE: 'danger',
}[method] || 'info')

const copyText = async (text) => {
  try {
    await navigator.clipboard.writeText(text || '')
    ElMessage.success('已复制')
  } catch {
    const textarea = document.createElement('textarea')
    textarea.value = text || ''
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
    ElMessage.success('已复制')
  }
}

onMounted(fetchCatalog)
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; }
.spacer { flex: 1; }
.summary { color: var(--text-secondary); font-size: 13px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.path-cell { display: flex; align-items: center; gap: 2px; min-width: 0; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.perm-tag { margin: 1px 2px 1px 0; }
.muted { color: var(--text-secondary); font-size: 12px; }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
</style>
