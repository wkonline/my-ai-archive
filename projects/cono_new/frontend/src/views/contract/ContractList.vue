80<template>
  <div>
    <!-- 业务洞察 -->
    <el-row :gutter="12" class="insight-row">
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="年度合同业绩"
          :value="totalWan"
          unit="万"
          :subtitle="`累计合同 ${stats.count} 份 · 未完结 ${stats.pending_count || 0} · 已完结 ${stats.done_count || 0}`"
          :badge="`${chartYear} 年度`"
          :icon="TrendCharts"
        >
          <BaseChart :option="monthlyChartOption" height="220px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="客户合同额 Top5"
          :value="topCustomerWan"
          unit="万"
          :subtitle="topCustomerSubtitle"
          badge="客户排名"
          :icon="User"
        >
          <BaseChart :option="topCustomerChartOption" height="220px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="业务员业绩占比"
          :value="salesmanTopShare"
          unit="%"
          :subtitle="salesmanSubtitle"
          badge="年度占比"
          :icon="PieChart"
        >
          <BaseChart :option="salesmanChartOption" height="220px" />
        </InsightCard>
      </el-col>
    </el-row>

    <!-- 搜索工具栏 -->
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增合同</el-button>
        <el-button v-if="canExport" class="btn-export" @click="exportContracts"><el-icon><Download /></el-icon>&nbsp;数据导出</el-button>
        <el-button class="btn-goods" @click="goContractProduct"><el-icon><Goods /></el-icon>&nbsp;合同产品展示</el-button>
        <span class="spacer"></span>
        <el-button size="small" class="btn-filter" @click="toggleFilter">{{ filterVisible ? '收起' : '展开' }} <el-icon><ArrowDown v-if="!filterVisible" /><ArrowUp v-else /></el-icon></el-button>
      </div>
      <div class="selection-bar">
        <div class="selection-info">
          <span class="selected-count" :class="{ active: selectedRows.length }">已选 <strong>{{ selectedRows.length }}</strong> 条</span>
          <span class="stat-text">共 {{ total }} 条记录</span>
          <span class="selection-divider"></span>
          <el-button link size="small" :disabled="!list.length" @click="toggleSelectAll">
            {{ allSelected ? '取消全选' : '全选本页' }}
          </el-button>
          <el-button link size="small" :disabled="!list.length" @click="invertSelection">反选</el-button>
          <el-button link size="small" type="primary" :disabled="!selectedRows.length" @click="clearSelection">清空选择</el-button>
          <span v-if="selectedRows.length > 1" class="selection-hint">单据转换仅支持单选</span>
        </div>
        <div class="selection-actions">
          <el-button
            class="btn-delivery"
            type="primary"
            :disabled="selectedRows.length !== 1"
            title="选择 1 条合同后生成发货单"
            @click="goDelivery"
          >
            <el-icon><Van /></el-icon>&nbsp;生成发货单
          </el-button>
          <el-button
            class="btn-plan"
            type="primary"
            plain
            :disabled="selectedRows.length !== 1"
            title="选择 1 条合同后生成生产计划"
            @click="goPlan"
          >
            <el-icon><Calendar /></el-icon>&nbsp;生成生产计划
          </el-button>
        </div>
      </div>
      <el-collapse-transition>
        <el-form v-show="filterVisible" inline class="search-form">
          <el-form-item label="日期范围">
            <el-date-picker v-model="searchRange" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" style="width:260px" @change="fetchList" />
          </el-form-item>
          <el-form-item label="状态">
            <el-radio-group v-model="searchStatus" @change="fetchList">
              <el-radio-button :value="''">全部</el-radio-button>
              <el-radio-button :value="'invoiced_debt'">已开票欠款</el-radio-button>
              <el-radio-button :value="'uninvoiced'">未开票合同</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="检索">
            <el-input v-model="searchKeyword" placeholder="请输入公司名称或合同号" clearable style="width:220px" @keyup.enter="fetchList" />
          </el-form-item>
          <el-form-item>
            <el-button @click="fetchList"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
            <el-button @click="resetSearch"><el-icon><Refresh /></el-icon>&nbsp;重置</el-button>
          </el-form-item>
        </el-form>
      </el-collapse-transition>
    </el-card>

<!-- 列表 -->
    <el-card shadow="never">
      <div v-if="isMobile" class="scroll-tip">
        <el-icon><Sort /></el-icon>
        左右滑动表格可查看其它列
      </div>
      <el-table ref="tableRef" :data="list" stripe border v-loading="loading" row-key="id" @sort-change="onSortChange" @selection-change="onSelectionChange">
        <el-table-column type="selection" width="46" fixed="left" />
        <el-table-column type="expand" width="42" fixed="left">
          <template #default="{ row }">
            <div class="expand-wrap">
              <el-table
                v-if="row.products && row.products.length"
                :data="row.products"
                size="small"
                border
                class="detail-table"
              >
                <el-table-column type="index" label="序号" width="60" align="center" />
                <el-table-column prop="category_name" label="产品名称" min-width="140" show-overflow-tooltip />
                <el-table-column prop="product_model" label="产品型号" min-width="150" show-overflow-tooltip />
                <el-table-column prop="contract_type_display" label="服务类型" width="100" align="center" />
                <el-table-column prop="quantity" label="数量" width="80" align="right" />
                <el-table-column prop="unit" label="单位" width="70" align="center" />
                <el-table-column label="单价" width="110" align="right">
                  <template #default="{ row: item }">¥{{ money(item.price) }}</template>
                </el-table-column>
                <el-table-column label="金额" width="120" align="right">
                  <template #default="{ row: item }">
                    <span class="amount-cell">¥{{ money(item.total_price) }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="description" label="备注" min-width="140" show-overflow-tooltip />
              </el-table>
              <div v-else class="empty-detail">暂无合同产品</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="order_number" label="序号" :width="isMobile ? 52 : 100" align="center" fixed />
        <el-table-column prop="customer_name" label="客户名称" :min-width="isMobile ? 140 : 180" fixed show-overflow-tooltip />
        <el-table-column prop="date" label="合同日期" width="105" sortable="custom" />
        <el-table-column prop="contract_number" label="合同编号" min-width="155">
          <template #default="{ row }">
            <router-link :to="`/contract/${row.id}`" class="link-cell">{{ row.contract_number }}</router-link>
          </template>
        </el-table-column>
        <el-table-column prop="total_price" label="合同金额" width="115" align="right">
          <template #default="{ row }">
            <span class="price">¥{{ Number(row.total_price || 0).toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="回款金额" width="110" align="right">
          <template #default="{ row }">
            <span>¥{{ Number(row.total_collection || 0).toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="开票金额" width="110" align="right">
          <template #default="{ row }">
            <span>¥{{ Number(row.total_invoice || 0).toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column label="回款比例" width="100" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-progress :percentage="row.payment_ratio || 0" :stroke-width="8" :status="row.payment_completed ? 'success' : ''" />
          </template>
        </el-table-column>
        <el-table-column label="开票比例" width="100" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-progress :percentage="row.invoice_ratio || 0" :stroke-width="8" :status="row.invoice_completed ? 'success' : ''" />
          </template>
        </el-table-column>
        <el-table-column label="尾款" width="110" align="right">
          <template #default="{ row }">
            <span style="color:#f56c6c;font-weight:600">¥{{ Number(row.outstanding_balance || 0).toLocaleString() }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="saler_name" label="业务经理" width="90" show-overflow-tooltip />
        <el-table-column v-if="!isMobile" label="操作" class-name="op-cell" width="220" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
            <el-button v-if="row.attachment" class="op-btn op-download" size="small" @click="downloadAttachment(row)">
              <el-icon><Download /></el-icon>&nbsp;文件
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-row">
        <el-pagination
          v-model:current-page="page"
          :page-size="page_size"
          :total="total"
          layout="total, prev, pager, next, jumper"
          @current-change="fetchList"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Download, Search, Refresh, TrendCharts, PieChart, List, Edit, ArrowDown, ArrowUp, Goods, Delete, Sort, Van, Calendar } from '@element-plus/icons-vue'
import request from '../../api/request'
import { hasPerm, requirePerm } from '../../utils/perm'
import { download } from '../../utils/download'
import BaseChart from '../../components/BaseChart.vue'
import InsightCard from '../../components/InsightCard.vue'
import { pickColors } from '../../components/chartColors'
import { useSystemSettingStore } from '../../stores/systemSetting'

const router = useRouter()

// 手机端（≤768px）：隐藏操作列后，Element Plus 仍按 width=280 为该列留出滚动宽度，
// 滑到最右是一段空白。用 v-if 真正移除该列，列宽才会重算。
const isMobile = ref(false)
const mobileQuery = window.matchMedia('(max-width: 768px)')
const syncIsMobile = () => { isMobile.value = mobileQuery.matches }
syncIsMobile()

// ===== 数据 =====
const list = ref([])
const total = ref(0)
const page = ref(1)
// 每页条数由「系统设置」统一配置，路由守卫已预加载，这里直接取
const settingStore = useSystemSettingStore()
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const tableRef = ref(null)
const selectedRows = ref([])
const allSelected = computed(() => list.value.length > 0 && selectedRows.value.length === list.value.length)
const money = (value) => Number(value || 0).toLocaleString('zh-CN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const stats = ref({ count: 0, total_amount: 0, pending_count: 0, done_count: 0 })
// ===== 图表数据 =====
const chartYear = ref(new Date().getFullYear())
const chartData = ref({ monthly: [], top_customers: [], salesman: [] })

const monthlyChartOption = computed(() => {
  const colors = pickColors(chartData.value.monthly.length)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 20, right: 15, top: 28, bottom: 20, containLabel: true },
    xAxis: { type: 'category', data: chartData.value.monthly.map(i => i.month), axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
    series: [{
      type: 'bar',
      data: chartData.value.monthly.map((i, idx) => ({
        value: i.amount,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
      })),
      barMaxWidth: 28,
    }]
  }
})

const formatWan = (value) => {
  const wan = Number(value || 0) / 10000
  return `${wan.toFixed(1)}万`
}

const topCustomerChartOption = computed(() => {
  const colors = pickColors(chartData.value.top_customers.length)
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const item = Array.isArray(params) ? params[0] : params
        if (!item) return ''
        return `${item.name}<br/>合同额：${money(item.value)} 元（${formatWan(item.value)}）`
      },
    },
    // 金额标签放在柱条末端，横轴刻度不再显示，避免窄卡片里数字互相重叠。
    grid: { left: 4, right: 56, top: 8, bottom: 4, containLabel: true },
    xAxis: {
      type: 'value',
      axisLabel: { show: false },
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: '#eef3f8' } },
    },
    yAxis: {
      type: 'category',
      data: chartData.value.top_customers.map(i => i.name),
      axisLabel: { fontSize: 10, width: 92, overflow: 'truncate' },
    },
    series: [{
      type: 'bar',
      data: chartData.value.top_customers.map((i, idx) => ({
        value: i.value,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [0, 4, 4, 0] }
      })),
      barMaxWidth: 16,
      label: {
        show: true,
        position: 'right',
        distance: 4,
        fontSize: 10,
        color: '#4a5a6a',
        formatter: (item) => formatWan(item.value),
      },
    }]
  }
})

const salesmanChartOption = computed(() => {
  const colors = pickColors(chartData.value.salesman.length)
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    series: [{
      type: 'pie',
      radius: ['40%', '66%'],
      center: ['50%', '43%'],
      data: chartData.value.salesman,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      color: colors,
    }]
  }
})

const yearTotal = computed(() => chartData.value.monthly.reduce((sum, item) => sum + Number(item.amount || 0), 0))
const totalWan = computed(() => (yearTotal.value / 10000).toFixed(1))
const topCustomer = computed(() => chartData.value.top_customers[0] || null)
const topCustomerWan = computed(() => (Number(topCustomer.value?.value || 0) / 10000).toFixed(1))
const topCustomerSubtitle = computed(() => {
  if (!topCustomer.value) return '本年度暂无客户合同数据'
  const top5Total = chartData.value.top_customers.reduce((sum, item) => sum + Number(item.value || 0), 0)
  const share = yearTotal.value ? Math.round((top5Total / yearTotal.value) * 100) : 0
  return `${topCustomer.value.name} · 前五占年度 ${share}%`
})
const salesmanTop = computed(() => chartData.value.salesman[0] || null)
const salesmanTopShare = computed(() => {
  const total = chartData.value.salesman.reduce((sum, item) => sum + Number(item.value || 0), 0)
  return total ? Math.round((Number(salesmanTop.value?.value || 0) / total) * 100) : 0
})
const salesmanSubtitle = computed(() => {
  if (!salesmanTop.value) return '本年度暂无业务员业绩数据'
  return `${salesmanTop.value.name} · 共 ${chartData.value.salesman.length} 位业务员`
})

const searchRange = ref(null)
const searchStatus = ref('')
const searchKeyword = ref('')
const filterVisible = ref(true)
const sortField = ref('')
const sortOrder = ref('')

// ===== 方法 =====
const fetchStats = async () => {
  try {
    const data = await request.get('/contract/stats/')
    stats.value = { count: 0, total_amount: 0, pending_count: 0, done_count: 0, ...data }
  } catch {}
}

const fetchCharts = async () => {
  try {
    const data = await request.get('/contract/charts/')
    chartYear.value = data.year || new Date().getFullYear()
    chartData.value = {
      monthly: data.monthly || [],
      top_customers: data.top_customers || [],
      salesman: data.salesman || [],
    }
  } catch {}
}

const fetchList = async () => {
  tableRef.value?.clearSelection()
  selectedRows.value = []
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (searchRange.value?.length === 2) {
      params.start_date = searchRange.value[0]
      params.end_date = searchRange.value[1]
    }
    if (searchStatus.value) params.status = searchStatus.value
    if (searchKeyword.value) params.keyword = searchKeyword.value
    if (sortField.value) params.order_by = sortField.value + (sortOrder.value === 'descending' ? '-' : '')
    const data = await request.get('/contract/', { params })
    list.value = (data.results || []).map(item => ({
      ...item,
      payment_ratio: Math.round((Number(item.total_collection) / Number(item.total_price) || 0) * 100),
      invoice_ratio: Math.round((Number(item.total_invoice) / Number(item.total_price) || 0) * 100),
    }))
    total.value = data.count || 0
  } finally { loading.value = false }
}

const resetSearch = () => {
  searchRange.value = null
  searchStatus.value = ''
  searchKeyword.value = ''
  page.value = 1
  fetchList()
}

const toggleFilter = () => { filterVisible.value = !filterVisible.value }
const onSortChange = ({ prop, order }) => {
  sortField.value = prop || ''
  sortOrder.value = order || ''
  fetchList()
}

const onSelectionChange = (rows) => { selectedRows.value = rows }
const toggleSelectAll = () => { tableRef.value?.toggleAllSelection() }
const clearSelection = () => { tableRef.value?.clearSelection() }
const invertSelection = () => {
  const selectedIds = new Set(selectedRows.value.map(row => row.id))
  tableRef.value?.clearSelection()
  list.value.forEach(row => {
    if (!selectedIds.has(row.id)) tableRef.value?.toggleRowSelection(row, true)
  })
}

const selectedContract = () => {
  if (selectedRows.value.length !== 1) {
    ElMessage.warning('请先选择 1 条合同')
    return null
  }
  return selectedRows.value[0]
}

const goDelivery = () => {
  const row = selectedContract()
  if (!row) return
  if (!requirePerm(['delivery_add'], '新增发货单')) return
  if (row.shipping_completed) {
    ElMessage.warning('该合同已发货完成，无需再生成发货单')
    return
  }
  router.push({ path: '/delivery/new', query: { contract: row.id } })
}

const goPlan = () => {
  const row = selectedContract()
  if (!row) return
  if (!requirePerm(['plan_add'], '新增生产计划')) return
  router.push({ path: '/plan/new', query: { contract: row.id } })
}

// 跳转到独立页面
const openAdd = () => { if (!requirePerm(['contract_add', 'contract_create'], '新增合同')) return; router.push('/contract/new') }
const openEdit = (row) => { if (!requirePerm(['contract_edit'], '编辑合同')) return; router.push(`/contract/edit/${row.id}`) }

const handleDelete = async (row) => {
  if (!requirePerm(['contract_delete'], '删除合同')) return
  await ElMessageBox.confirm(`确认删除合同 ${row.contract_number}？`, '提示', { type: 'warning' })
  await request.delete(`/contract/${row.id}/`)
  ElMessage.success('删除成功')
  fetchList()
  fetchStats()
}

const downloadAttachment = (row) => {
  window.open(`/media/${row.attachment}`, '_blank')
}

const goContractProduct = () => router.push('/contract-product')

const canExport = computed(() => hasPerm('contract_download_excel'))

const exportContracts = async () => {
  if (!requirePerm(['contract_download_excel'], '导出合同')) return
  const params = {}
  if (searchRange.value?.length === 2) {
    params.start_date = searchRange.value[0]
    params.end_date = searchRange.value[1]
  }
  if (searchStatus.value) params.status = searchStatus.value
  if (searchKeyword.value) params.keyword = searchKeyword.value
  if (sortField.value) params.order_by = sortField.value + (sortOrder.value === 'descending' ? '-' : '')
  await download('/contract/export/', params, 'contract_data.xlsx')
}

onMounted(() => {
  mobileQuery.addEventListener('change', syncIsMobile)
  fetchList(); fetchStats(); fetchCharts()
})

onBeforeUnmount(() => {
  mobileQuery.removeEventListener('change', syncIsMobile)
})
</script>

<style scoped>
.insight-row { margin-bottom: 12px; }
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.spacer { flex: 1; }
.selection-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px dashed #e4e7ed;
}
.selection-info { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.selection-info .el-button + .el-button { margin-left: 0; }
.selection-divider { width: 1px; height: 16px; background: #e4e7ed; }
.selection-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.stat-text { color: #4a5a6a; font-size: 13px; }
.selection-hint { color: #e6a23c; font-size: 12px; }
.selected-count {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 10px;
  border-radius: 999px;
  background: #f2f4f7;
  color: #6b7a8a;
  font-size: 13px;
  font-weight: 600;
}
.selected-count.active { background: #eef3fb; color: var(--navy-600); }
.selected-count strong { font-size: 15px; }
.search-form { margin-top: 12px; }
.price { font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }

/* 工具栏按钮 */
.btn-add, .btn-import, .btn-export, .btn-goods, .btn-filter, .btn-delivery, .btn-plan { display: inline-flex; align-items: center; font-weight: 500; }
.btn-add { background: linear-gradient(135deg, #0078e0, #004a99); border-color: #005cc5; color: #fff; }
.btn-add:hover { background: linear-gradient(135deg, #60a5fa, #005cc5); border-color: #0078e0; color: #fff; }
.btn-export { background: linear-gradient(135deg, #8b5cf6, #7c3aed); border-color: #7c3aed; color: #fff; }
.btn-export:hover { background: linear-gradient(135deg, #a78bfa, #7c3aed); border-color: #8b5cf6; color: #fff; }
.btn-goods { background: linear-gradient(135deg, #f59e0b, #d97706); border-color: #d97706; color: #fff; }
.btn-goods:hover { background: linear-gradient(135deg, #fbbf24, #d97706); border-color: #f59e0b; color: #fff; }
.btn-filter { background: #f4f6f8; border-color: #dcdfe6; color: #606266; }
.btn-filter:hover { background: #eef2f7; color: var(--text-main); }

/* 列表文字统一 12px */
:deep(.el-table) {
  font-size: 12px;
}
:deep(.el-table th.el-table__cell) {
  font-size: 12px;
  font-weight: 600;
}
:deep(.el-table td.el-table__cell) {
  font-size: 12px;
}
:deep(.el-table .cell) {
  font-size: 12px;
}
:deep(.el-table .el-progress__text) {
  font-size: 11px;
}

/* 操作列按钮：编辑/删除/文件 默认 12px */
.op-btn {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  border-radius: 6px;
  font-size: 12px !important;
  line-height: 1;
}
:deep(.op-btn .el-button__text),
:deep(.op-btn span) { font-size: 12px !important; }
.link-cell {
  color: #0078e0;
  text-decoration: none;
  &:hover { text-decoration: underline; }
}
.op-btn .el-icon { font-size: 12px !important; }
.op-btn + .op-btn { margin-left: 4px; }
.op-edit { color: #f59e0b; border-color: #fcd34d; background: #fffbeb; }
.op-edit:hover { background: #f59e0b; color: #fff; border-color: #f59e0b; }
.op-download { color: #10b981; border-color: #6ee7b7; background: #ecfdf5; }
.op-download:hover { background: #10b981; color: #fff; border-color: #10b981; }
</style>
