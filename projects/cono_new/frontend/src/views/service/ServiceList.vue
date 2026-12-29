<template>
  <div>
    <!-- 工具栏 -->
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增登记</el-button>
        <el-button class="btn-export" @click="exportData"><el-icon><Download /></el-icon>&nbsp;数据下载</el-button>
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
        </div>
        <div class="selection-actions">
          <el-button
            class="btn-quotation"
            type="primary"
            :disabled="!selectedRows.length"
            title="选中同一客户的多行，同型号会自动合并数量并转到产品报价单"
            @click="goQuotation"
          >
            <el-icon><Document /></el-icon>&nbsp;转到报价单
          </el-button>
        </div>
      </div>
    </el-card>

    <!-- 业务洞察 -->
    <el-row :gutter="12" class="insight-row">
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="年度售后趋势"
          :value="yearTotal"
          unit="条"
          subtitle="本年度每月售后板子数量"
          :badge="`${new Date().getFullYear()} 年度`"
          :icon="TrendCharts"
        >
          <BaseChart :option="monthOption" height="220px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="近三年维修对比"
          :value="threeYearTotal"
          unit="条"
          :subtitle="`覆盖 ${threeYearCount} 个年度 · 按月对比`"
          badge="趋势对比"
          :icon="Histogram"
        >
          <BaseChart :option="threeYearOption" height="220px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="客户维修 Top5"
          :value="topCustomerShare"
          unit="%"
          :subtitle="topCustomerSubtitle"
          badge="客户占比"
          :icon="PieChart"
        >
          <BaseChart :option="pieOption" height="220px" />
        </InsightCard>
      </el-col>
    </el-row>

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
          <el-form-item label="日期范围">
            <el-date-picker v-model="searchRange" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" style="width:260px" />
          </el-form-item>
          <el-form-item label="客户">
            <el-input v-model="searchCustomer" placeholder="客户名称" clearable style="width:180px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item label="关键词">
            <el-input v-model="searchKeyword" placeholder="型号/产品名称" clearable style="width:200px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-card>

    <!-- 列表 -->
    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 售后列表</span>
      </template>
      <el-table ref="tableRef" :data="list" stripe border v-loading="loading" row-key="id" @selection-change="onSelectionChange">
        <el-table-column type="selection" width="45" fixed />
        <el-table-column prop="order_number" label="序号" width="50" align="center" fixed />
        <el-table-column prop="customer_name" label="客户名称" width="200" show-overflow-tooltip fixed />
        <el-table-column prop="productcategory_name" label="产品名称" width="120" show-overflow-tooltip />
        <el-table-column prop="product_model" label="型号" width="140" show-overflow-tooltip />
        <el-table-column prop="service_number" label="维修编号" width="135">
          <template #default="{ row }">
            <el-link type="primary" @click="openDetail(row)">{{ row.service_number }}</el-link>
          </template>
        </el-table-column>
        <el-table-column prop="product_number" label="电路板编号" width="100" show-overflow-tooltip />
        <el-table-column prop="warranty_display" label="质保情况" width="95" align="center" />
        <el-table-column prop="warranty_end_display" label="维修情况" width="95" align="center">
          <template #default="{ row }">
            <span :class="['status-badge', row.warranty_end_display === '正在维修' ? 'status-repairing' : 'status-normal']">{{ row.warranty_end_display }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="return_status_display" label="返件情况" width="95" align="center">
          <template #default="{ row }">
            <span :class="['status-badge', row.return_status_display === '未发货' ? 'status-not-shipped' : 'status-normal']">{{ row.return_status_display }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="date" label="接收时间" width="105" align="center" />
        <el-table-column prop="description" label="备注" show-overflow-tooltip />
        <el-table-column label="操作" class-name="op-cell" width="250" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button><el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
            <el-button class="op-btn op-copy" size="small" @click="openCopy(row)"><el-icon><CopyDocument /></el-icon>&nbsp;复制</el-button>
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
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Download, Search, Refresh, TrendCharts, Histogram, PieChart, List, Edit, Delete, CopyDocument, Document } from '@element-plus/icons-vue'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'
import { download } from '../../utils/download'
import BaseChart from '../../components/BaseChart.vue'
import InsightCard from '../../components/InsightCard.vue'
import { pickColors } from '../../components/chartColors'
import { useSystemSettingStore } from '../../stores/systemSetting'

const router = useRouter()
const list = ref([])
const total = ref(0)
const page = ref(1)
// 每页条数由「系统设置」统一配置，路由守卫已预加载，这里直接取
const settingStore = useSystemSettingStore()
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const searchRange = ref(null)
const searchCustomer = ref('')
const searchKeyword = ref('')
const selectedRows = ref([])
const tableRef = ref(null)
const allSelected = computed(() => list.value.length > 0 && selectedRows.value.length === list.value.length)

const chartData = ref({})

const yearTotal = computed(() => (chartData.value.chart_month_values || []).reduce((sum, value) => sum + Number(value || 0), 0))
const threeYearCount = computed(() => (chartData.value.chart_three_years || []).length)
const threeYearTotal = computed(() => (chartData.value.chart_three_years || []).reduce(
  (sum, item) => sum + (item.values || []).reduce((s, value) => s + Number(value || 0), 0), 0))
const topCustomerName = computed(() => (chartData.value.chart_customer_labels || [])[0] || '')
const topCustomerShare = computed(() => {
  const total = yearTotal.value
  return total ? Math.round((Number((chartData.value.chart_customer_values || [])[0] || 0) / total) * 100) : 0
})
const topCustomerSubtitle = computed(() => topCustomerName.value
  ? `${topCustomerName.value} · 本年度客户维修占比`
  : '本年度暂无客户维修数据')

const monthOption = computed(() => ({
  tooltip: { trigger: 'axis' },
  grid: { left: 20, right: 15, top: 28, bottom: 20, containLabel: true },
  xAxis: { type: 'category', data: chartData.value.chart_months || [], axisLabel: { fontSize: 10 } },
  yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
  series: [{
    type: 'bar',
    data: chartData.value.chart_month_values || [],
    barMaxWidth: 26,
    itemStyle: {
      color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
        { offset: 0, color: '#2dd4bf' },
        { offset: 1, color: '#14b8a6' }
      ]},
      borderRadius: [4, 4, 0, 0]
    }
  }]
}))

const threeYearOption = computed(() => {
  const years = chartData.value.chart_three_years || []
  const colors = pickColors(years.length)
  return {
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11, overflow: 'truncate', width: 90, ellipsis: '..' }, itemWidth: 14, itemHeight: 10 },
    grid: { left: 20, right: 15, top: 28, bottom: 30, containLabel: true },
    xAxis: { type: 'category', data: chartData.value.chart_months || [], axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
    series: years.map((item, i) => ({
      name: String(item.year),
      type: 'bar',
      data: item.values,
      barMaxWidth: 22,
      itemStyle: { color: colors[i % colors.length], borderRadius: [4, 4, 0, 0] }
    }))
  }
})

const pieOption = computed(() => {
  const labels = chartData.value.chart_customer_labels || []
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: {
      bottom: 0, type: 'scroll', orient: 'horizontal',
      textStyle: { color: '#4a5a6a', fontSize: 11 },
      itemWidth: 12, itemHeight: 8, pageIconSize: 8,
    },
    series: [{
      type: 'pie',
      radius: ['40%', '66%'],
      center: ['50%', '43%'],
      data: labels.map((name, i) => ({
        name,
        value: (chartData.value.chart_customer_values || [])[i] || 0
      })),
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      color: pickColors(labels.length),
    }]
  }
})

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
    if (searchCustomer.value) params.customer_name = searchCustomer.value
    if (searchKeyword.value) params.keyword = searchKeyword.value
    const data = await request.get('/service/', { params })
    list.value = (data.results || data).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = data.count || list.value.length
  } finally {
    loading.value = false
  }
}

const fetchCharts = async () => {
  try {
    chartData.value = await request.get('/service/charts/')
  } catch {}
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

const onSearch = () => { page.value = 1; fetchList() }
const resetFilter = () => {
  searchRange.value = null
  searchCustomer.value = ''
  searchKeyword.value = ''
  page.value = 1
  fetchList()
}
const exportData = () => {
  const params = {}
  if (searchRange.value?.length === 2) {
    params.start_date = searchRange.value[0]
    params.end_date = searchRange.value[1]
  }
  if (searchCustomer.value) params.customer_name = searchCustomer.value
  if (searchKeyword.value) params.keyword = searchKeyword.value
  return download('/service/export/', params, 'service_data.xlsx')
}

const goQuotation = () => {
  if (!requirePerm(['quotation_add'], '转到报价单')) return
  if (!selectedRows.value.length) {
    ElMessage.warning('请先选择售后记录')
    return
  }
  const customerIds = new Set(selectedRows.value.map(row => row.customer))
  if (customerIds.size !== 1) {
    ElMessage.warning('请选择同一客户的售后记录')
    return
  }
  if (selectedRows.value.some(row => !row.productcategory || !row.product)) {
    ElMessage.warning('所选记录缺少产品名称或型号，无法转到报价单')
    return
  }

  const grouped = new Map()
  selectedRows.value.forEach(row => {
    const key = `${row.productcategory}_${row.product}`
    if (!grouped.has(key)) {
      grouped.set(key, {
        productcategory: row.productcategory,
        product: row.product,
        quantity: 0,
      })
    }
    grouped.get(key).quantity += 1
  })
  const items = Array.from(grouped.values()).map(item => ({
    ...item,
    service_type: 'repair',
    unit_price: 0,
    amount: 0,
    remark: '',
  }))
  const now = new Date()
  const date = [
    now.getFullYear(),
    String(now.getMonth() + 1).padStart(2, '0'),
    String(now.getDate()).padStart(2, '0'),
  ].join('-')
  sessionStorage.setItem('quotation_prefill', JSON.stringify({
    date,
    customer: selectedRows.value[0].customer,
    items,
  }))
  router.push('/quotation/new')
}

const openAdd = () => { if (!requirePerm(['service_add'], '新增售后')) return; router.push('/service/new') }
const openEdit = (row) => { if (!requirePerm(['service_edit'], '编辑售后')) return; router.push(`/service/edit/${row.id}`) }
// 售后没有独立的详情页，编号链接复用编辑页，因此也要校验编辑权限
const openDetail = (row) => { if (!requirePerm(['service_edit'], '查看售后详情')) return; router.push(`/service/edit/${row.id}`) }
const openCopy = (row) => { if (!requirePerm(['service_add', 'service_edit'], '复制售后')) return; router.push(`/service/edit/${row.id}?copy=1`) }

const handleDelete = async (row) => {
  if (!requirePerm(['service_delete'], '删除售后')) return
  try {
    await ElMessageBox.confirm(`确认删除该售后记录？`, '提示', { type: 'warning' })
    await request.delete(`/service/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
    fetchCharts()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

onMounted(() => {
  fetchList()
  fetchCharts()
})
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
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
.selection-actions { display: flex; align-items: center; gap: 8px; }
.stat-text { color: #4a5a6a; font-size: 13px; }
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
.insight-row { margin-bottom: 12px; }
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.op-copy { color: #6366f1 !important; border-color: #a5b4fc !important; background: #eaf5ff !important; }
.op-copy:hover { background: #6366f1 !important; color: #fff !important; border-color: #6366f1 !important; }
/* 表头与行样式 */
.el-table thead th { background: #f5f7fa; font-weight: 600; color: var(--text-main); font-size: 13px; }
.el-table td { font-size: 13px; }
.el-table tr:hover td { background: #f0f7ff !important; }
/* 状态列颜色更醒目 */
.status-badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 12px; font-weight: 600; }
.status-repairing { color: #f56c6c; border: 1px solid #f56c6c; background: #fef0f0; }
.status-not-shipped { color: #f56c6c; border: 1px solid #f56c6c; background: #fef0f0; }
.status-normal { color: #67c23a; border: 1px solid #67c23a; background: #f0f9eb; }
</style>
