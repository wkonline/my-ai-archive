<template>
  <div>
    <!-- 页头 -->
    <div class="page-head">
      <h2><el-icon><Promotion /></el-icon> 派任务单</h2>
      <div class="page-actions">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新派任务单</el-button>
        <el-button class="btn-export" @click="exportData"><el-icon><Download /></el-icon>&nbsp;数据下载</el-button>
      </div>
    </div>

    <!-- 检索条件 -->
    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title"><el-icon><Search /></el-icon> 检索条件</span>
          <el-link type="primary" :underline="false" @click="resetFilter"><el-icon><Refresh /></el-icon>&nbsp;清空条件</el-link>
        </div>
      </template>
      <div class="filter-body">
        <el-form inline @submit.prevent="onSearch">
          <el-form-item label="开始日期">
            <el-date-picker v-model="startDate" type="date" value-format="YYYY-MM-DD" placeholder="开始日期" style="width:160px" />
          </el-form-item>
          <el-form-item label="结束日期">
            <el-date-picker v-model="endDate" type="date" value-format="YYYY-MM-DD" placeholder="结束日期" style="width:160px" />
          </el-form-item>
          <el-form-item label="项目号/合同号">
            <el-input v-model="contractNumber" placeholder="项目号或合同号" clearable style="width:180px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item label="产品名称/型号">
            <el-input v-model="keyword" placeholder="产品名称或型号" clearable style="width:180px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-card>

    <!-- 统计 -->
    <el-row :gutter="12" class="stats-row">
      <el-col :span="8"><el-card shadow="hover" class="stat-card"><div class="stat-value">{{ stats.task_count || 0 }}</div><div class="stat-label">任务单数</div></el-card></el-col>
      <el-col :span="8"><el-card shadow="hover" class="stat-card"><div class="stat-value">{{ stats.total_qty || 0 }}</div><div class="stat-label">下单总数量</div></el-card></el-col>
      <el-col :span="8"><el-card shadow="hover" class="stat-card"><div class="stat-value" style="color:#0078e0">{{ Object.keys(stats.by_manufacturer || {}).length }}</div><div class="stat-label">负责人数</div></el-card></el-col>
    </el-row>

    <!-- 分组列表 -->
    <template v-for="(group, gi) in groups" :key="gi">
      <el-card shadow="never" class="group-card">
        <template #header>
          <div class="group-head">
            <span class="group-number">
              <el-icon><List /></el-icon>
              {{ group.is_temp ? `临时计划：${group.contract_number}` : `项目编号：${group.contract_number}` }}
            </span>
            <span class="group-tags">
              <el-tag v-if="group.customer_id" size="small" type="info">#{{ group.customer_id }}</el-tag>
              <el-tag size="small" :type="planStatusMeta(group.status).type">
                {{ group.status_display || planStatusMeta(group.status).label }}
              </el-tag>
              <el-tag size="small" type="info">{{ group.count }} 项产品</el-tag>
            </span>
          </div>
        </template>
        <div class="plan-summary">
          <span><strong>计划数量：</strong>{{ group.plan_quantity }} {{ group.unit }}</span>
          <span><strong>已派总量：</strong>{{ group.tasked_quantity }}</span>
          <span><strong>剩余可派：</strong>{{ group.remaining_quantity }}</span>
          <span><strong>生效日期：</strong>{{ group.effective_date || '—' }}</span>
          <span><strong>交货日期：</strong>{{ group.delivery_date || '—' }}</span>
        </div>
        <div v-if="group.projectParameters" class="info-bar">
          <strong>项目参数：</strong>
          <span v-for="(item, index) in projectParameterItems(group)" :key="`${item.label}-${index}`" class="info-item">
            {{ item.label }}：{{ item.value }}<span v-if="index < projectParameterItems(group).length - 1" class="info-sep">；</span>
          </span>
          <span v-if="!projectParameterItems(group).length">无</span>
        </div>
        <div v-if="hasPowerModelInfo(group)" class="info-bar">
          <strong>配置信息：</strong>
          <span v-for="(item, index) in powerModelConfigItems(group)" :key="item.label" class="info-item">
            {{ item.label }}：{{ item.value }}<span v-if="index < powerModelConfigItems(group).length - 1" class="info-sep">；</span>
          </span>
        </div>
        <el-table :data="group.rows" stripe border size="small">
          <el-table-column prop="order_number" label="序号" width="60" align="center" />
          <el-table-column label="产品名称" min-width="140">
            <template #default="{ row }">{{ row.plan_productcategory_name || row.productcategory || '—' }}</template>
          </el-table-column>
          <el-table-column label="产品型号" min-width="130">
            <template #default="{ row }">{{ row.plan_product_model || row.product || '—' }}</template>
          </el-table-column>
          <el-table-column label="下单数量" width="110" align="center">
            <template #default="{ row }">{{ row.quantity }} {{ group.unit }}</template>
          </el-table-column>
          <el-table-column prop="date" label="下发日期" width="105" align="center" />
          <el-table-column prop="production_man_name" label="负责人" min-width="100" />
          <el-table-column label="操作" class-name="op-cell" width="280" fixed="right" :show-overflow-tooltip="false">
            <template #default="{ row }">
              <el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
              <el-dropdown
                trigger="click"
                :disabled="generatingId === row.id"
                @command="(command) => generateTaskFile(row, command)"
              >
                <el-button class="op-btn op-detail" size="small" :loading="generatingId === row.id">
                  <el-icon><Document /></el-icon>&nbsp;生成文件
                  <el-icon class="dropdown-arrow"><ArrowDown /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="instruction">生产任务单技术说明</el-dropdown-item>
                    <el-dropdown-item command="accessory">附件生产任务单</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <div v-if="group.configuration" class="config-bar">
          <strong>备注：</strong>{{ group.configuration }}
        </div>
      </el-card>
    </template>
    <el-empty v-if="!loading && groups.length === 0" description="暂无任务单数据" />

    <div class="pagination-row">
      <el-pagination
        v-model:current-page="page"
        :page-size="page_size"
        :total="total"
        layout="total, prev, pager, next, jumper"
        @current-change="fetchList"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Download, Search, Refresh, Promotion, List, Edit, Delete, Document, ArrowDown } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'
import { download } from '../../utils/download'
import { projectParameterItems, powerModelConfigItems, planStatusMeta } from '../../utils/planDisplay'
import { useSystemSettingStore } from '../../stores/systemSetting'

const router = useRouter()
const list = ref([])
const total = ref(0)
const page = ref(1)
// 每页条数由「系统设置」统一配置，路由守卫已预加载，这里直接取
const settingStore = useSystemSettingStore()
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const startDate = ref('')
const endDate = ref('')
const contractNumber = ref('')
const keyword = ref('')
const stats = ref({})
const generatingId = ref(null)

const groups = computed(() => {
  // 用 Map 保留接口返回顺序；普通对象会把数字计划 ID 键按升序重排。
  const g = new Map()
  for (const row of list.value) {
    const key = row.contract || 'default'
    if (!g.has(key)) {
      g.set(key, {
        contract_number: row.plan_number || '',
        customer_id: row.customer_id || null,
        is_temp: row.is_temp_plan,
        status: row.plan_status,
        status_display: row.plan_status_display || '',
        plan_quantity: row.plan_quantity ?? 0,
        tasked_quantity: row.tasked_quantity ?? 0,
        remaining_quantity: row.remaining_quantity ?? 0,
        unit: row.unit_display || '',
        effective_date: row.effective_date || '',
        delivery_date: row.delivery_date || '',
        configuration: row.configuration || '',
        projectParameters: row.project_parameters || null,
        power_model_info: row.power_model_info || null,
        industry_attachment_display: row.industry_attachment_display || '',
        rows: [],
        count: 0
      })
    }
    g.get(key).rows.push(row)
    g.get(key).count++
  }
  return [...g.values()]
})

const hasPowerModelInfo = (group) => {
  const info = group.power_model_info || {}
  return Object.values(info).some(Boolean)
}

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (startDate.value) params.start_date = startDate.value
    if (endDate.value) params.end_date = endDate.value
    if (contractNumber.value) params.contract_number = contractNumber.value
    if (keyword.value) params.keyword = keyword.value
    const d = await request.get('/task/', { params })
    list.value = (d.results || d).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = d.count || list.value.length
  } finally {
    loading.value = false
  }
}

const fetchStats = async () => {
  try {
    stats.value = await request.get('/task/stats/')
  } catch {}
}

const onSearch = () => { page.value = 1; fetchList() }
const resetFilter = () => {
  startDate.value = ''
  endDate.value = ''
  contractNumber.value = ''
  keyword.value = ''
  page.value = 1
  fetchList()
}
const exportData = () => {
  const params = {}
  if (startDate.value) params.start_date = startDate.value
  if (endDate.value) params.end_date = endDate.value
  if (contractNumber.value) params.contract_number = contractNumber.value
  if (keyword.value) params.keyword = keyword.value
  return download('/task/export/', params, 'task_data.xlsx')
}

const openAdd = () => { if (!requirePerm(['task_add'], '派任务单')) return; router.push('/task/new') }
const openEdit = (row) => { if (!requirePerm(['task_edit'], '编辑任务单')) return; router.push(`/task/edit/${row.id}`) }

const errorDetail = (e) => {
  const data = e?.response?.data
  let detail = data?.detail
  if (!detail && data && typeof data === 'object') {
    const first = Object.values(data)[0]
    detail = Array.isArray(first) ? first[0] : first
  }
  return detail || e?.message || '网络异常'
}

const TASK_FILE_ACTIONS = {
  instruction: {
    url: 'generate-instruction',
    label: '生产任务单技术说明',
  },
  accessory: {
    url: 'generate-accessory-task',
    label: '附件生产任务单',
  },
}

const generateTaskFile = async (row, kind = 'instruction') => {
  const action = TASK_FILE_ACTIONS[kind]
  if (!action) return
  if (!requirePerm(['task_edit', 'task_add'], `生成${action.label}`)) return
  generatingId.value = row.id
  try {
    const result = await request.post(`/task/${row.id}/${action.url}/`, {}, {
      timeout: 120000,
      silent: true,
    })
    const pdf = result?.pdf
    if (!pdf?.generated) {
      ElMessage.error(`${action.label}生成失败：${pdf?.error || '未知错误'}`)
      return
    }
    ElMessage.success(`${action.label}已生成：${pdf.filename}`)
  } catch (e) {
    ElMessage.error(`${action.label}生成失败：${errorDetail(e)}`)
  } finally {
    generatingId.value = null
  }
}

const handleDelete = async (row) => {
  if (!requirePerm(['task_delete'], '删除任务单')) return
  try {
    await ElMessageBox.confirm(`确认删除该任务单？`, '提示', { type: 'warning' })
    await request.delete(`/task/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

onMounted(() => {
  fetchList()
  fetchStats()
})
</script>

<style scoped>
.page-actions { display: flex; align-items: center; gap: 8px; }
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.stats-row { margin-bottom: 12px; }
.stat-card { text-align: center; }
.stat-value { font-size: 24px; font-weight: 700; color: #0078e0; }
.stat-label { font-size: 12px; color: #909399; margin-top: 4px; }
.group-card { margin-bottom: 14px; }
/* 备注行紧贴表格底边：与生产计划的合并信息行保持一致，不留 8px 空隙 */
.config-bar { margin-top: 0; padding: 8px 12px; border-radius: 0 0 4px 4px; background: #f5f7fa; border: 1px solid #ebeef5; border-left: 3px solid #0078e0; font-size: 13px; color: var(--text-main); line-height: 1.6; white-space: pre-wrap; word-break: break-word; }
.config-bar strong { color: #1a2533; }
.group-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.group-number { display: inline-flex; align-items: center; gap: 6px; font-size: 15px; font-weight: 700; color: #1a2533; }
.group-tags { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
.plan-summary { display: flex; flex-wrap: wrap; gap: 8px 20px; padding: 9px 12px; border-bottom: 1px solid #ebeef5; background: #fafcff; font-size: 13px; color: #606266; }
.plan-summary strong { color: #303133; }
.info-bar { padding: 8px 12px; border-bottom: 1px solid #ebeef5; background: #fff; font-size: 13px; color: #606266; line-height: 1.7; }
.info-bar strong { color: #303133; }
.info-item { color: #606266; }
.info-sep { color: #c0c4cc; }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.dropdown-arrow { margin-left: 2px; }
</style>
