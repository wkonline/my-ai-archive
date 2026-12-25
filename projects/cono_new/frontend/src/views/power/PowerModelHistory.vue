<template>
  <div>
    <div class="page-head">
      <h2>电源型号历史</h2>
      <div class="page-actions">
        <el-button @click="$router.push('/power-model')"><el-icon><Plus /></el-icon>&nbsp;新建选型</el-button>
        <el-button v-if="canBackfill" :loading="backfilling" @click="backfillPlans"><el-icon><Upload /></el-icon>&nbsp;从生产计划生成</el-button>
        <el-button v-if="canExport" @click="exportList"><el-icon><Download /></el-icon>&nbsp;导出</el-button>
      </div>
    </div>

    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title"><el-icon><Search /></el-icon> 检索条件</span>
          <el-link type="primary" :underline="false" @click="resetFilter"><el-icon><Refresh /></el-icon>&nbsp;清空条件</el-link>
        </div>
      </template>
      <el-form inline @submit.prevent="onSearch">
        <el-form-item label="型号">
          <el-input v-model="keyword" placeholder="完整型号关键词" clearable style="width:220px" @keyup.enter="onSearch" @clear="onSearch" />
        </el-form-item>
        <el-form-item label="行业">
          <el-select v-model="industry" placeholder="全部行业" clearable filterable style="width:190px">
            <el-option v-for="item in industries" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
          </el-select>
        </el-form-item>
        <el-form-item label="创建日期">
          <el-date-picker v-model="dateRange" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" style="width:260px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card shadow="never">
      <el-table :data="list" stripe border v-loading="loading">
        <el-table-column prop="model_code" label="完整型号" min-width="210" show-overflow-tooltip />
        <el-table-column prop="industry_code" label="行业" width="90" align="center" />
        <el-table-column prop="rule_version_no" label="规则版本" width="110" align="center" />
        <el-table-column prop="created_by_name" label="创建人" width="110" />
        <el-table-column prop="created_at" label="创建时间" width="170" />
        <el-table-column prop="remark" label="备注" min-width="160" show-overflow-tooltip />
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="openDetail(row)">查看</el-button>
            <el-button link type="primary" size="small" @click="copyCode(row)">复制</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-row">
        <el-pagination v-model:current-page="page" :page-size="pageSize" :total="total" layout="total, prev, pager, next" @current-change="fetchList" />
      </div>
    </el-card>

    <el-dialog v-model="detailVisible" title="型号详情" width="760px" destroy-on-close>
      <template v-if="detail">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="完整型号">{{ detail.model_code }}</el-descriptions-item>
          <el-descriptions-item label="规则版本">{{ detail.rule_version_no || '-' }}</el-descriptions-item>
          <el-descriptions-item label="应用行业">{{ detail.industry_code || '-' }}</el-descriptions-item>
          <el-descriptions-item label="创建人">{{ detail.created_by_name || '-' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ detail.created_at || '-' }}</el-descriptions-item>
          <el-descriptions-item label="备注">{{ detail.remark || '-' }}</el-descriptions-item>
        </el-descriptions>
        <el-divider content-position="left">分段拆解</el-divider>
        <el-table :data="detail.parameter_snapshot?.segments || []" size="small" border>
          <el-table-column prop="field_name" label="字段" min-width="130" />
          <el-table-column prop="code" label="编码" width="100" />
          <el-table-column prop="display" label="含义" min-width="150" show-overflow-tooltip />
          <el-table-column prop="unit" label="单位" width="80" />
        </el-table>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, Download, Search, Refresh, Upload } from '@element-plus/icons-vue'
import request from '../../api/request'
import { download } from '../../utils/download'
import { hasPerm } from '../../utils/perm'

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(50)
const loading = ref(false)
const keyword = ref('')
const industry = ref('')
const dateRange = ref([])
const industries = ref([])
const detailVisible = ref(false)
const detail = ref(null)
const canExport = computed(() => hasPerm('power_model_export'))
const canBackfill = computed(() => hasPerm('power_model_save'))
const backfilling = ref(false)

const params = () => {
  const result = { page: page.value, page_size: pageSize.value }
  if (keyword.value) result.keyword = keyword.value
  if (industry.value) result.industry = industry.value
  if (dateRange.value?.length === 2) {
    result.date_from = dateRange.value[0]
    result.date_to = dateRange.value[1]
  }
  return result
}

const fetchList = async () => {
  loading.value = true
  try {
    const data = await request.get('/power-model/records/', { params: params() })
    list.value = data.results || data || []
    total.value = data.count ?? list.value.length
  } finally { loading.value = false }
}

const loadIndustries = async () => {
  try {
    const data = await request.get('/power-model/bootstrap/', { silent: true })
    industries.value = data.industries || []
  } catch { /* 页面仍可使用型号搜索 */ }
}

const onSearch = () => { page.value = 1; fetchList() }
const resetFilter = () => {
  keyword.value = ''
  industry.value = ''
  dateRange.value = []
  onSearch()
}

const openDetail = async (row) => {
  try {
    detail.value = await request.get(`/power-model/records/${row.id}/`)
    detailVisible.value = true
  } catch { /* 拦截器已提示 */ }
}

const copyCode = async (row) => {
  try {
    await navigator.clipboard.writeText(row.model_code)
    ElMessage.success('型号已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选择型号')
  }
}

const backfillPlans = async () => {
  backfilling.value = true
  try {
    const result = await request.post('/power-model/records/backfill-plans/', {})
    const unmatched = result.unmatched_count
      ? `，未匹配 ${result.unmatched_count} 个：${result.unmatched.slice(0, 5).join('、')}${result.unmatched_count > 5 ? ' 等' : ''}`
      : ''
    ElMessage.success(`匹配完成：新增 ${result.created} 条，已存在 ${result.existing} 条${unmatched}`)
    fetchList()
  } finally { backfilling.value = false }
}

const exportList = () => {
  download('/power-model/records/export/', params(), 'power_model_records.xlsx')
}

onMounted(() => { fetchList(); loadIndustries() })
</script>

<style scoped>
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
</style>
