<template>
  <div>
    <div class="page-head">
      <h2>生产计划</h2>
      <div class="page-actions">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增计划</el-button>
        <el-button class="btn-parse" :loading="parsing" @click="parseProjectParameters"><el-icon><MagicStick /></el-icon>&nbsp;批量识别备注</el-button>
        <el-button class="btn-export" @click="exportData"><el-icon><Download /></el-icon>&nbsp;数据下载</el-button>
      </div>
    </div>

    <!-- 业务洞察 -->
    <el-row :gutter="12" class="insight-row">
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="生产状态结构"
          :value="stats.total_qty || 0"
          unit="台"
          :subtitle="`待排产 ${stats.pending || 0} · 生产中 ${stats.in_production || 0} · 部分完成 ${stats.partial || 0} · 已完成 ${stats.completed || 0}`"
          :badge="`${stats.year || new Date().getFullYear()} 年度`"
          :icon="PieChart"
        >
          <BaseChart :option="statusChartOption" height="160px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="月度计划量趋势"
          :value="peakMonthValue"
          unit="台"
          :subtitle="`${peakMonthLabel}为年度高峰 · 按月计划数量`"
          badge="月度趋势"
          :icon="TrendCharts"
        >
          <BaseChart :option="monthlyPlanOption" height="160px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="电源型号 Top5"
          :value="topModelShare"
          unit="%"
          :subtitle="topModelSubtitle"
          badge="型号占比"
          :icon="Histogram"
        >
          <BaseChart :option="topModelChartOption" height="160px" />
        </InsightCard>
      </el-col>
    </el-row>

    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title"><el-icon><Search /></el-icon> 检索条件</span>
          <el-link type="primary" :underline="false" @click="resetFilter"><el-icon><Refresh /></el-icon>&nbsp;清空条件</el-link>
        </div>
      </template>
      <div class="filter-body">
        <el-form inline @submit.prevent="onSearch">
          <el-form-item label="日期范围">
            <el-date-picker v-model="dateRange" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" style="width:260px" />
          </el-form-item>
          <el-form-item label="快速检索">
            <el-input v-model="keyword" placeholder="产品名称、型号或合同号" clearable style="width:280px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
          </el-form-item>
        </el-form>
        <div class="quick-filter">
          <span class="quick-label">快捷筛选：</span>
          <el-radio-group v-model="filters.status" @change="handleStatusChange">
            <el-radio-button :value="''">全部</el-radio-button>
            <el-radio-button :value="1">待排产</el-radio-button>
            <el-radio-button :value="2">生产中</el-radio-button>
            <el-radio-button :value="4">部分完成</el-radio-button>
            <el-radio-button :value="3">已完成</el-radio-button>
          </el-radio-group>
        </div>
      </div>
    </el-card>

    <template v-for="(group, gi) in groups" :key="gi">
      <el-card shadow="never" class="group-card">
        <template #header>
          <div class="group-head">
            <span class="group-number">
              <el-icon><List /></el-icon> 项目编号：{{ group.contract_number }}
              <el-tag v-if="group.reserveBatch" size="small" type="warning" effect="plain">无合同·备用编号</el-tag>
            </span>
            <span class="group-actions">
              <el-button class="op-btn op-edit" size="small" @click="openProjectEdit(group)">
                <el-icon><Edit /></el-icon>&nbsp;编辑项目
              </el-button>
              <el-button v-if="group.reserveBatch" class="op-btn op-link" size="small" @click="openLinkContract(group)">
                <el-icon><Link /></el-icon>&nbsp;关联合同
              </el-button>
              <el-tag size="small" class="btn-tech-outline">{{ group.count }} 项产品</el-tag>
            </span>
          </div>
        </template>
        <el-table :data="group.rows" stripe border size="small" :span-method="spanMethod" :row-class-name="rowClassName">
          <el-table-column prop="order_number" label="序号" width="60" align="center">
            <template #default="{ row }">
              <div v-if="row._rowType === 'project'" class="project-params">
                <span class="param-title">项目参数：</span><span class="param-values"><span v-for="(item, index) in projectParameterItems(group)" :key="`${item.label}-${index}`" class="param-item"><span class="param-label">{{ item.label }}：</span><span class="param-text">{{ item.value }}</span><span v-if="index < projectParameterItems(group).length - 1" class="param-sep">；</span></span><span v-if="!projectParameterItems(group).length">无</span></span>
              </div>
              <template v-else>{{ row.order_number }}</template>
            </template>
          </el-table-column>
          <el-table-column prop="productcategory_name" label="产品名称" min-width="140">
            <template #default="{ row }">
              <template v-if="row._rowType === 'config'">
                <div class="config-details">
                  <span class="config-title">配置信息：</span><span class="config-values"><span v-for="(item, index) in powerModelConfigItems(row)" :key="item.label" class="config-item"><span class="config-label">{{ item.label }}：</span><span class="config-text">{{ item.value }}</span><span v-if="index < powerModelConfigItems(row).length - 1" class="config-sep">；</span></span></span>
                </div>
                <div class="config-line"><strong>备注：</strong>{{ row.configuration || '无' }}</div>
              </template>
              <template v-else>{{ row.productcategory_name }}</template>
            </template>
          </el-table-column>
          <el-table-column prop="product_model" label="型号" min-width="120" />
          <el-table-column prop="quantity" label="数量" width="70" align="center" />
          <el-table-column prop="unit_display" label="单位" width="60" align="center" />
          <el-table-column prop="completed_status" label="生产状态" width="100" align="center">
            <template #default="{ row }">
              <template v-if="row._rowType === 'main'">
                <span v-if="row.completed_status === 1" style="color:#f56c6c">待排产</span>
                <span v-else-if="row.completed_status === 2" style="color:#e6a23c">生产中</span>
                <span v-else-if="row.completed_status === 4" style="color:#ff7d00;font-weight:600">部分完成</span>
                <span v-else style="color:#67c23a">已完成</span>
              </template>
            </template>
          </el-table-column>
          <el-table-column label="已派单/已发" width="110" align="center">
            <template #default="{ row }">
              <span v-if="row._rowType === 'main'" class="progress-cell">
                {{ row.tasked_quantity ?? 0 }} / {{ row.delivered_quantity ?? 0 }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="effective_date" label="生效日期" width="105" align="center" />
          <el-table-column prop="delivery_date" label="交货日期" width="105" align="center" />
          <el-table-column prop="production_man_name" label="制单人" min-width="100" />
          <el-table-column label="操作" class-name="op-cell" width="230" fixed="right" :show-overflow-tooltip="false">
            <template #default="{ row }">
              <template v-if="row._rowType === 'main'">
                <el-button class="op-btn op-edit" size="small" @click="openRowEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
                <el-button class="op-btn op-copy" size="small" @click="openCopy(row)"><el-icon><CopyDocument /></el-icon>&nbsp;复制</el-button>
                <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
              </template>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </template>

    <el-dialog v-model="linkDialog.visible" title="关联合同" width="460px">
      <el-form label-width="90px">
        <el-form-item label="备用编号">
          <el-input :model-value="linkDialog.code" disabled />
        </el-form-item>
        <el-form-item label="合同编号" required>
          <el-select v-model="linkDialog.contract" filterable placeholder="选择要关联的合同" style="width:100%">
            <el-option v-for="c in contractOptions" :key="c.id" :label="c.contract_number" :value="c.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <div class="link-tip">
        关联后该批次下的所有计划都会挂到选中的合同上，备用编号作为审计线索保留。
      </div>
      <template #footer>
        <el-button @click="linkDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="linkDialog.saving" @click="submitLinkContract">确认关联</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="copyDialog.visible" title="复制生产计划" width="480px">
      <el-form label-width="100px">
        <el-form-item label="原项目编号">
          <el-input :model-value="copyDialog.sourceNumber" disabled />
        </el-form-item>
        <el-form-item label="产品">
          <el-input :model-value="copyDialog.product" disabled />
        </el-form-item>
        <el-form-item label="新项目编号" required>
          <el-input v-model="copyDialog.projectNumber" maxlength="20" clearable
                    placeholder="输入合同编号或新的备用编号" @keyup.enter="submitCopy" />
        </el-form-item>
      </el-form>
      <div class="link-tip">
        输入已有合同编号会复制到该项目；输入新编号会创建无合同备用编号。
        目标项目还没有项目参数时，会一并复制原项目的柜体、方向和线缆配置。
      </div>
      <template #footer>
        <el-button @click="copyDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="copyDialog.saving" @click="submitCopy">保存为新计划</el-button>
      </template>
    </el-dialog>

    <div class="pagination-row">
      <el-pagination v-model:current-page="page" :page-size="page_size" :total="total" layout="total, prev, pager, next" @current-change="fetchList" />
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Download, Search, Refresh, TrendCharts, PieChart, Histogram, List, Edit, Delete, Link, CopyDocument, MagicStick } from '@element-plus/icons-vue'
import request from '../../api/request'
import BaseChart from '../../components/BaseChart.vue'
import InsightCard from '../../components/InsightCard.vue'
import { pickColors } from '../../components/chartColors'
import { useSystemSettingStore } from '../../stores/systemSetting'
import { useDictStore } from '../../stores/dictCache'
import { requirePerm } from '../../utils/perm'
import { download } from '../../utils/download'
import { projectParameterItems, powerModelConfigItems } from '../../utils/planDisplay'

const router = useRouter()
const settingStore = useSystemSettingStore()
const dictStore = useDictStore()
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const parsing = ref(false)
const dateRange = ref([])
const contractNumber = ref('')
const keyword = ref('')
// 用 reactive 统一管理筛选参数，避免类型问题
const filters = reactive({
  status: '',  // 空字符串=全部，1=待生产，2=生产中，3=已完成
})
const stats = ref({})

const statusChartOption = computed(() => {
  const rows = [
    { name: '待排产', value: Number(stats.value.pending || 0), itemStyle: { color: '#f56c6c' } },
    { name: '生产中', value: Number(stats.value.in_production || 0), itemStyle: { color: '#e6a23c' } },
    { name: '部分完成', value: Number(stats.value.partial || 0), itemStyle: { color: '#ff7d00' } },
    { name: '已完成', value: Number(stats.value.completed || 0), itemStyle: { color: '#67c23a' } },
  ]
  const data = rows.some(item => item.value > 0) ? rows : []
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, textStyle: { fontSize: 11 }, itemWidth: 12, itemHeight: 8 },
    series: [{
      type: 'pie',
      radius: ['38%', '64%'],
      center: ['50%', '43%'],
      data,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
    }]
  }
})

const monthlyValues = computed(() => stats.value.monthly_values || [])
const peakMonthIndex = computed(() => {
  const values = monthlyValues.value
  return values.length ? values.indexOf(Math.max(...values)) : -1
})
const peakMonthValue = computed(() => peakMonthIndex.value >= 0 ? Number(monthlyValues.value[peakMonthIndex.value] || 0) : 0)
const peakMonthLabel = computed(() => peakMonthIndex.value >= 0 ? (stats.value.months || [])[peakMonthIndex.value] || '' : '暂无数据')
const monthlyPlanOption = computed(() => {
  const colors = pickColors(monthlyValues.value.length)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 20, right: 15, top: 20, bottom: 12, containLabel: true },
    xAxis: { type: 'category', data: stats.value.months || [], axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
    series: [{
      type: 'bar',
      data: monthlyValues.value.map((value, idx) => ({
        value,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
      })),
      barMaxWidth: 26,
    }]
  }
})

const topModel = computed(() => (stats.value.top_models || [])[0] || null)
const topModelShare = computed(() => {
  const total = Number(stats.value.total_qty || 0)
  return total ? Math.round((Number(topModel.value?.value || 0) / total) * 100) : 0
})
const topModelSubtitle = computed(() => topModel.value
  ? `${topModel.value.name} · 占年度计划 ${topModelShare.value}%`
  : '本年度暂无型号计划数据')
const topModelChartOption = computed(() => {
  const data = stats.value.top_models || []
  const colors = pickColors(data.length)
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 20, right: 15, top: 20, bottom: 12, containLabel: true },
    xAxis: { type: 'value' },
    yAxis: { type: 'category', data: data.map(item => item.name), axisLabel: { fontSize: 10 } },
    series: [{
      type: 'bar',
      data: data.map((item, idx) => ({
        value: item.value,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [0, 4, 4, 0] }
      })),
      barMaxWidth: 18,
    }]
  }
})

const groups = computed(() => {
  const g = new Map()
  for (const row of list.value) {
    // 合同优先：挂了正式合同就按合同分组，备用编号只在无合同时用
    const key = row.contract ? `contract:${row.contract}` : `reserve:${row.reserve_batch || row.reserve_code || 'none'}`
    if (!g.has(key)) {
      g.set(key, {
        contract_number: row.plan_number || row.reserve_code || '备用编号',
        customer: row.contract ? (row.customer_name || '') : '临时备用计划',
        contractId: row.contract || null,
        reserveBatch: row.contract ? null : row.reserve_batch,
        reserveCode: row.contract ? '' : row.reserve_code,
        projectParameters: null,
        rows: [], count: 0,
      })
    }
    const group = g.get(key)
    if (!group.projectParameters && row.project_parameters) {
      group.projectParameters = row.project_parameters
    }
    group.rows.push({ ...row, _rowType: 'main' })
    group.rows.push({ ...row, _rowType: 'config' })
    group.count++
  }
  for (const group of g.values()) {
    group.rows.push({ _rowType: 'project' })
  }
  return [...g.values()]
})

const parseProjectParameters = async () => {
  if (!requirePerm(['plan_edit'], '批量识别备注')) return
  try {
    await ElMessageBox.confirm(
      '将按项目汇总生产计划备注，识别柜体、方向、显示和线缆参数；备注中没有的字段使用默认值，已有非默认参数不会被覆盖。',
      '批量识别备注',
      { type: 'warning', confirmButtonText: '开始识别', cancelButtonText: '取消' }
    )
  } catch { return }
  parsing.value = true
  try {
    const result = await request.post('/plan/parse-project-parameters/', {}, {
      timeout: 120000,
      silent: true,
    })
    const summary = `识别完成：处理 ${result.processed} 个项目，新增 ${result.created} 个、更新 ${result.updated} 个、跳过 ${result.skipped} 个`
    if (result.failed) {
      ElMessage.warning(`${summary}，失败 ${result.failed} 个`)
    } else {
      ElMessage.success(summary)
    }
    await fetchList()
  } catch (e) {
    if (e?.code === 'ECONNABORTED') {
      ElMessage.error('识别失败：请求超时，请稍后重试')
    } else if (e?.response?.status) {
      const data = e.response.data
      let detail = data?.detail
      if (!detail && data && typeof data === 'object') {
        const first = Object.values(data)[0]
        detail = Array.isArray(first) ? first[0] : first
      }
      ElMessage.error(`识别失败（HTTP ${e.response.status}）：${detail || '请查看后端日志'}`)
    } else {
      ElMessage.error(`识别失败：${e?.message || '网络异常'}`)
    }
  } finally { parsing.value = false }
}

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value, ordering: '-id' }
    if (dateRange.value?.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (contractNumber.value) params.contract_number = contractNumber.value
    if (keyword.value) params.keyword = keyword.value
    if (filters.status !== '') params.completed_status = filters.status
    console.log('[PlanList] fetchList params:', params)
    const d = await request.get('/plan/', { params })
    const results = d.results || d
    list.value = results.map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = d.count || list.value.length
    console.log('[PlanList] fetched', list.value.length, 'items')
  } catch (e) {
    console.error('[PlanList] fetchList error:', e)
  } finally {
    loading.value = false
  }
}

const fetchStats = async () => {
  try {
    // 四张卡片是"本年度总览"，只按年份统计，不传任何列表筛选参数；
    // 传了 completed_status 会让卡片跟着快捷筛选变，看着像年度数据被改小。
    stats.value = await request.get('/plan/stats/')
  } catch {}
}

const onSearch = () => {
  page.value = 1
  fetchList()
}

// 当用户点击快捷筛选时触发：只影响下方列表，年度卡片不重算
const handleStatusChange = () => {
  page.value = 1
  fetchList()
}

const resetFilter = () => {
  dateRange.value = []
  contractNumber.value = ''
  keyword.value = ''
  filters.status = ''
  page.value = 1
  fetchList()
  fetchStats()
}

const exportData = () => {
  const params = {}
  if (dateRange.value?.length === 2) {
    params.start_date = dateRange.value[0]
    params.end_date = dateRange.value[1]
  }
  if (contractNumber.value) params.contract_number = contractNumber.value
  if (keyword.value) params.keyword = keyword.value
  if (filters.status !== '') params.completed_status = filters.status
  return download('/plan/export/', params, 'plan_data.xlsx')
}
const openAdd = () => { if (!requirePerm(['plan_add'], '新增生产计划')) return; router.push('/plan/new') }
const openProjectEdit = (group) => {
  if (!requirePerm(['plan_edit'], '编辑项目生产计划')) return
  if (!group.contractId && !group.reserveBatch && !group.reserveCode) {
    ElMessage.warning('该项目缺少项目编号，无法编辑')
    return
  }
  const query = group.contractId
    ? { contract: group.contractId }
    : (group.reserveBatch ? { reserve_batch: group.reserveBatch } : { reserve: group.reserveCode })
  router.push({ path: '/plan/edit-project', query })
}

const openRowEdit = (row) => {
  if (!requirePerm(['plan_edit'], '编辑生产计划')) return
  const query = row.contract
    ? { contract: row.contract }
    : (row.reserve_batch ? { reserve_batch: row.reserve_batch } : { reserve: row.reserve_code })
  if (!query.contract && !query.reserve_batch && !query.reserve) {
    ElMessage.warning('该产品缺少项目编号，无法编辑')
    return
  }
  query.plan = row.id
  router.push({ path: '/plan/edit-project', query })
}

const copyDialog = reactive({
  visible: false, row: null, sourceNumber: '', product: '',
  projectNumber: '', saving: false,
})

const openCopy = (row) => {
  if (!requirePerm(['plan_add'], '复制生产计划')) return
  copyDialog.row = row
  copyDialog.sourceNumber = row.plan_number || row.reserve_code || ''
  copyDialog.product = [row.productcategory_name, row.product_model].filter(Boolean).join(' / ')
  copyDialog.projectNumber = ''
  copyDialog.visible = true
}

const submitCopy = async () => {
  const projectNumber = copyDialog.projectNumber.trim()
  if (!projectNumber) { ElMessage.warning('请填写新的项目编号'); return }
  copyDialog.saving = true
  try {
    await request.post(`/plan/${copyDialog.row.id}/copy/`, { project_number: projectNumber })
    ElMessage.success(`已复制到项目 ${projectNumber}`)
    copyDialog.visible = false
    fetchList()
    fetchStats()
  } catch (e) {
    const data = e?.response?.data
    ElMessage.error(data?.project_number?.[0] || data?.detail || '复制失败')
  } finally {
    copyDialog.saving = false
  }
}

const handleDelete = async (row) => {
  if (!requirePerm(['plan_delete'], '删除生产计划')) return
  try {
    await ElMessageBox.confirm(`确认删除该生产计划？`, '提示', { type: 'warning' })
    await request.delete(`/plan/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
    fetchStats()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

// 备用编号批次关联合同：整批一起挂，避免同批次里一部分有合同一部分没有
const linkDialog = reactive({ visible: false, batchId: null, code: '', contract: null, saving: false })
const contractOptions = computed(() => dictStore.contracts)

const openLinkContract = async (group) => {
  if (!requirePerm(['plan_edit'], '关联合同')) return
  try { await dictStore.fetchAll() } catch {}
  linkDialog.batchId = group.reserveBatch
  linkDialog.code = group.reserveCode || group.contract_number
  linkDialog.contract = null
  linkDialog.visible = true
}

const submitLinkContract = async () => {
  if (!linkDialog.contract) { ElMessage.warning('请选择要关联的合同'); return }
  linkDialog.saving = true
  try {
    await request.post('/plan/link-contract/', { batch: linkDialog.batchId, contract: linkDialog.contract })
    ElMessage.success('已关联合同，该批次计划状态已重新推导')
    linkDialog.visible = false
    fetchList()
    fetchStats()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '关联失败')
  } finally { linkDialog.saving = false }
}

const spanMethod = ({ row, column }) => {
  if (row._rowType === 'project') {
    if (column.label === '序号') return [1, 11]
    return [0, 0]
  }
  if (row._rowType === 'config') {
    // 合并信息行从「产品名称」一直占到最后一列（操作列），整行铺满
    if (column.label === '产品名称') return [1, 11]
    return [0, 0]
  }
  if (column.label === '序号') return [2, 1]
  return [1, 1]
}
const rowClassName = ({ row }) => {
  if (row._rowType === 'project') return 'project-row'
  return row._rowType === 'config' ? 'config-row' : ''
}

onMounted(() => {
  console.log('[PlanList] mounted')
  fetchList()
  fetchStats()
})
</script>

<style scoped>
.page-actions { display: flex; align-items: center; gap: 8px; }
.btn-parse { color: #5b8db8; border-color: #b8d4e8; background: #f4f9fd; }
.btn-parse:hover { color: #fff; background: #5b8db8; border-color: #5b8db8; }
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.quick-filter { display: flex; align-items: center; gap: 10px; padding: 10px 0; border-top: 1px dashed #d6ecff; }
.quick-label { color: #4a5a6a; font-size: 13px; }
.insight-row { margin-bottom: 12px; }
.group-card { margin-bottom: 14px; }
.group-head { display: flex; align-items: center; justify-content: space-between; }
.group-number { display: inline-flex; align-items: center; gap: 6px; font-size: 15px; font-weight: 700; color: #1a2533; }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.group-card :deep(.project-row td) { background: #eef7ff !important; }
.group-card :deep(.project-row td .cell) { line-height: 1.6; white-space: normal; word-break: break-word; }
.project-params { text-align: left; font-size: 12px; line-height: 1.6; }
.project-params .param-title { font-weight: 700; }
.param-values { display: inline; }
.param-item { display: inline; }
.param-label { color: #94a3b8; }
.param-text { color: #5b8db8; }
.param-sep { color: #cbd5e1; }
.group-card :deep(.config-row td) { background: #f9f9f9 !important; }
/* 合并信息铺满整行后不再受列宽挤压，应换行完整展示；EP 默认 nowrap + ellipsis 会截断长文本 */
.group-card :deep(.config-row td .cell) { line-height: 1.6; white-space: normal; word-break: break-word; }
.group-card :deep(.config-row strong) { color: #1a2533; }
.config-line { line-height: 1.6; color: #5b8db8; }
.config-details { display: flex; flex-wrap: wrap; align-items: baseline; line-height: 1.7; white-space: normal; word-break: break-word; }
.config-details .config-title { font-weight: 700; }
.config-values { display: inline-flex; flex-wrap: wrap; align-items: baseline; }
.config-item { display: inline-flex; align-items: baseline; }
.config-label { color: #94a3b8; }
.config-text { color: #5b8db8; }
.config-sep { color: #cbd5e1; }
.group-actions { display: inline-flex; align-items: center; gap: 8px; }
.progress-cell { font-variant-numeric: tabular-nums; color: #4a5a6a; }
.op-copy { color: #6366f1 !important; border-color: #a5b4fc !important; background: #eaf5ff !important; }
.op-copy:hover { background: #6366f1 !important; color: #fff !important; border-color: #6366f1 !important; }
.link-tip { font-size: 12px; color: #909399; line-height: 1.6; }
</style>
