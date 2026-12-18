<template>
  <div class="progress-page">
    <div class="page-head">
      <div>
        <h2>项目进度</h2>
        <p class="page-sub">按项目跟踪筹备、采购、生产、包装入库和客户发货 · 默认只看未发完项目</p>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="fetchData">
          <el-icon><Refresh /></el-icon>&nbsp;刷新
        </el-button>
      </div>
    </div>

    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      show-icon
      :closable="false"
      class="load-error"
    />

    <div class="stat-grid">
      <button
        v-for="card in statCards"
        :key="card.key"
        class="stat-card"
        :class="{ active: isActive(card) }"
        :style="{ '--accent': card.color }"
        @click="selectStat(card)"
      >
        <span class="stat-value">{{ card.value }}</span>
        <span class="stat-label">{{ card.label }}</span>
        <span class="stat-bar" />
      </button>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filter-row">
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          value-format="YYYY-MM-DD"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          style="width: 240px"
        />
        <el-input
          v-model="keyword"
          placeholder="项目编号、客户、产品名称或型号"
          clearable
          style="width: 260px"
          @keyup.enter="onSearch"
        />
        <el-select v-model="statusFilter" placeholder="全部阶段" clearable style="width: 145px" @change="onSearch">
          <el-option label="全部阶段" value="" />
          <el-option v-for="item in statusOptions" :key="item.value" :label="item.label" :value="item.value" />
        </el-select>
        <el-checkbox v-model="onlyOverdue" @change="onSearch">仅看逾期</el-checkbox>
        <el-checkbox v-model="onlyMissing" @change="onSearch">仅看缺资料</el-checkbox>
        <el-button type="primary" @click="onSearch">
          <el-icon><Search /></el-icon>&nbsp;查询
        </el-button>
        <el-button @click="resetFilter">清空</el-button>
      </div>
    </el-card>

    <div class="view-bar">
      <el-radio-group v-model="view">
        <el-radio-button value="board">看板</el-radio-button>
        <el-radio-button value="timeline">时间轴</el-radio-button>
        <el-radio-button value="list">列表</el-radio-button>
      </el-radio-group>
      <span class="view-summary">当前 {{ rows.length }} 个项目</span>
    </div>

    <ProgressBoard
      v-if="view === 'board'"
      :rows="rows"
      :loading="loading"
      @select="openDetail"
    />
    <ProgressTimeline
      v-else-if="view === 'timeline'"
      :rows="rows"
      :loading="loading"
      @select="openDetail"
    />
    <template v-else>
      <ProgressTable
        :rows="pagedRows"
        :loading="loading"
        :start-index="(page - 1) * pageSize"
        @select="openDetail"
      />
      <div class="pagination-row">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="rows.length"
          layout="total, prev, pager, next, jumper"
        />
      </div>
    </template>

    <ProgressDrawer
      v-model="drawerVisible"
      :project="selected"
      @view-files="goProjectFiles"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Refresh, Search } from '@element-plus/icons-vue'
import request from '../../api/request'
import { useSystemSettingStore } from '../../stores/systemSetting'
import ProgressBoard from './project-progress/ProgressBoard.vue'
import ProgressTimeline from './project-progress/ProgressTimeline.vue'
import ProgressTable from './project-progress/ProgressTable.vue'
import ProgressDrawer from './project-progress/ProgressDrawer.vue'

const router = useRouter()
const settingStore = useSystemSettingStore()
const pageSize = computed(() => Number(settingStore.pageSize) || 20)

const rows = ref([])
const summary = ref({
  year: new Date().getFullYear(),
  total: 0,
  by_status: {},
  overdue: 0,
  missing_drawings: 0,
  missing: 0,
})
const loading = ref(false)
const loadError = ref('')
const page = ref(1)
const view = ref('board')
const dateRange = ref([])
const keyword = ref('')
const statusFilter = ref('')
const onlyOverdue = ref(false)
const onlyMissing = ref(false)
const drawerVisible = ref(false)
const selected = ref(null)

const statusOptions = [
  { value: 'plan', label: '生产计划' },
  { value: 'preparation', label: '项目筹备' },
  { value: 'purchase', label: '待采购' },
  { value: 'production', label: '生产中' },
  { value: 'packaging', label: '包装入库' },
  { value: 'shipping', label: '待发货' },
  { value: 'completed', label: '已完成' },
]

const statCards = computed(() => {
  const byStatus = summary.value.by_status || {}
  const year = summary.value.year || new Date().getFullYear()
  return [
    { key: 'all', label: `${year} 年项目`, value: summary.value.total || 0, color: '#1f5fbf' },
    { key: 'preparation', label: '筹备中', value: byStatus.preparation || 0, color: '#409eff', status: 'preparation' },
    { key: 'purchase', label: '待采购', value: byStatus.purchase || 0, color: '#b88230', status: 'purchase' },
    { key: 'production', label: '生产中', value: byStatus.production || 0, color: '#e6a23c', status: 'production' },
    { key: 'packaging', label: '包装入库', value: byStatus.packaging || 0, color: '#36cfc9', status: 'packaging' },
    { key: 'shipping', label: '待发货', value: byStatus.shipping || 0, color: '#67c23a', status: 'shipping' },
    { key: 'overdue', label: '逾期', value: summary.value.overdue || 0, color: '#f56c6c', overdue: true },
    { key: 'missing', label: '缺资料', value: summary.value.missing ?? summary.value.missing_drawings ?? 0, color: '#ff9f43', missing: true },
  ]
})

const isActive = (card) => {
  if (card.key === 'all') return !statusFilter.value && !onlyOverdue.value && !onlyMissing.value
  if (card.status) return statusFilter.value === card.status && !onlyOverdue.value && !onlyMissing.value
  if (card.overdue) return onlyOverdue.value
  if (card.missing) return onlyMissing.value
  return false
}

const pagedRows = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return rows.value.slice(start, start + pageSize.value)
})

const fetchData = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const params = { all: 1 }
    if (dateRange.value?.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (keyword.value.trim()) params.keyword = keyword.value.trim()
    if (statusFilter.value) params.status = statusFilter.value
    if (onlyOverdue.value) params.overdue = 1
    if (onlyMissing.value) params.missing = 1
    const data = await request.get('/project-progress/', {
      params,
      timeout: 60000,
    })
    rows.value = data.results || []
    summary.value = data.summary || {
      year: new Date().getFullYear(),
      total: rows.value.length,
      by_status: {},
      overdue: 0,
      missing_drawings: 0,
      missing: 0,
    }
  } catch (error) {
    rows.value = []
    summary.value = {
      year: new Date().getFullYear(),
      total: 0,
      by_status: {},
      overdue: 0,
      missing_drawings: 0,
      missing: 0,
    }
    const status = error?.response?.status
    if (!status) {
      loadError.value = '项目进度加载超时或无法连接 API，请检查后端服务是否运行。'
    } else if (status === 404) {
      loadError.value = '项目进度接口不存在，请部署新版 API 并重启 cono_api。'
    } else if (status === 403) {
      loadError.value = '没有项目进度查看权限（plan_list）。'
    } else if (status === 500) {
      loadError.value = '项目进度加载失败：数据库可能未完成迁移，请检查 API 日志或执行 python manage.py migrate。'
    } else {
      loadError.value = `项目进度加载失败（HTTP ${status}），请查看后端日志。`
    }
  } finally {
    loading.value = false
  }
}

const onSearch = () => {
  page.value = 1
  fetchData()
}

const resetFilter = () => {
  dateRange.value = []
  keyword.value = ''
  statusFilter.value = ''
  onlyOverdue.value = false
  onlyMissing.value = false
  onSearch()
}

const selectStat = (card) => {
  statusFilter.value = card.status || ''
  onlyOverdue.value = Boolean(card.overdue)
  onlyMissing.value = Boolean(card.missing)
  onSearch()
}

const openDetail = (row) => {
  selected.value = row
  drawerVisible.value = true
}

const goProjectFiles = () => {
  if (!selected.value?.contract_id) return
  drawerVisible.value = false
  router.push({
    path: '/contract-file',
    query: { contract: selected.value.contract_id },
  })
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.progress-page { padding-bottom: 12px; }
.load-error { margin-bottom: 12px; }
.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.page-head h2 { margin: 0; color: #303133; font-size: 20px; }
.page-sub { margin: 5px 0 0; color: #909399; font-size: 12px; }
.stat-grid {
  display: grid;
  grid-template-columns: repeat(8, minmax(95px, 1fr));
  gap: 10px;
  margin-bottom: 12px;
}
.stat-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  overflow: hidden;
  padding: 12px 14px 13px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
  cursor: pointer;
  text-align: left;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
}
.stat-card:hover {
  border-color: var(--accent);
  box-shadow: 0 4px 14px rgb(0 0 0 / 7%);
  transform: translateY(-1px);
}
.stat-card.active {
  border-color: var(--accent);
  box-shadow: 0 0 0 1px var(--accent) inset;
}
.stat-value {
  color: var(--accent);
  font-size: 23px;
  font-weight: 700;
  line-height: 1.1;
}
.stat-label { color: #606266; font-size: 12px; }
.stat-bar {
  position: absolute;
  right: 0;
  bottom: 0;
  left: 0;
  height: 3px;
  background: var(--accent);
  opacity: 0.55;
}
.filter-card { margin-bottom: 12px; }
.filter-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.view-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
}
.view-summary { color: #909399; font-size: 12px; }
.pagination-row {
  display: flex;
  justify-content: flex-end;
  padding: 14px 0 2px;
}
@media (max-width: 1200px) {
  .stat-grid { grid-template-columns: repeat(4, minmax(95px, 1fr)); }
}
@media (max-width: 700px) {
  .stat-grid { grid-template-columns: repeat(2, minmax(95px, 1fr)); }
  .filter-row :deep(.el-date-editor),
  .filter-row :deep(.el-input) { width: 100% !important; }
}
</style>
