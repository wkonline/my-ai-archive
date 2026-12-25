<template>
  <div>
    <!-- 工具栏 -->
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增登记</el-button>
        <el-button class="btn-import" @click="openBatchAdd"><el-icon><List /></el-icon>&nbsp;批量登记</el-button>
        <el-button class="btn-goods" @click="openKnowledge"><el-icon><Reading /></el-icon>&nbsp;知识库搜索</el-button>
        <span class="spacer"></span>
        <el-button class="btn-export" @click="exportData"><el-icon><Download /></el-icon>&nbsp;数据下载</el-button>
        <span class="stat-text">共 {{ total }} 条记录</span>
      </div>
    </el-card>

    <!-- 业务洞察 -->
    <el-row :gutter="12" class="insight-row">
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="年度维修趋势"
          :value="yearTotal"
          unit="条"
          subtitle="本年度每月维修板子数量"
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
          title="维修人员占比"
          :value="topRepairmanShare"
          unit="%"
          :subtitle="topRepairmanSubtitle"
          badge="本月占比"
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
            <el-date-picker v-model="dateRange" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" style="width:260px" />
          </el-form-item>
          <el-form-item label="产品搜索">
            <el-input v-model="keyword" placeholder="产品名称或型号" clearable style="width:200px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item label="客户名称">
            <el-input v-model="searchCustomer" placeholder="客户名称" clearable style="width:180px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;点击搜索</el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-card>

    <!-- 分组卡片列表 -->
    <template v-for="row in list" :key="row.id">
      <el-card shadow="never" class="record-card">
        <template #header>
          <div class="record-head">
            <span class="record-number"><el-icon><Document /></el-icon> 项目编号：<el-link type="primary" :underline="false">{{ row.service_number }}</el-link></span>
            <div><el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
              <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
            </div>
          </div>
        </template>
        <el-table :data="[row]" stripe border size="small" style="table-layout:fixed;width:100%">
          <el-table-column prop="order_number" label="序号" width="60" align="center" />
          <el-table-column prop="customer_name" label="客户名称" min-width="180" show-overflow-tooltip />
          <el-table-column prop="productcategory_name" label="产品名称" min-width="140" show-overflow-tooltip />
          <el-table-column prop="product_model" label="产品型号" min-width="130" show-overflow-tooltip />
          <el-table-column prop="product_number" label="电路板编号" min-width="120" show-overflow-tooltip />
          <el-table-column prop="warranty_display" label="质保状态" width="95" align="center" />
          <el-table-column prop="repairman_name" label="维修工程师" min-width="115" />
          <el-table-column prop="service_date" label="接收时间" width="105" align="center" />
          <el-table-column prop="repair_date" label="维修完成时间" width="120" align="center" />
        </el-table>
        <div class="detail-row"><span class="detail-label">故障现象</span><span class="detail-value">{{ row.fault_text }}</span></div>
        <div class="detail-row"><span class="detail-label">故障原因</span><span class="detail-value">{{ row.fault_reason }}</span></div>
        <div class="detail-row"><span class="detail-label">维修方法</span><span class="detail-value">{{ row.repair_method }}</span></div>
      </el-card>
    </template>
    <el-empty v-if="!loading && list.length === 0" description="暂无维修记录" />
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
import { Plus, Download, Search, Refresh, TrendCharts, Histogram, PieChart, List, Reading, Document, Edit, Delete } from '@element-plus/icons-vue'
import BaseChart from '../../components/BaseChart.vue'
import InsightCard from '../../components/InsightCard.vue'
import { pickColors } from '../../components/chartColors'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'
import { download } from '../../utils/download'
import { useSystemSettingStore } from '../../stores/systemSetting'

const router = useRouter()
const list = ref([])
const total = ref(0)
const page = ref(1)
// 每页条数由「系统设置」统一配置，路由守卫已预加载，这里直接取
const settingStore = useSystemSettingStore()
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const dateRange = ref([])
const keyword = ref('')
const searchCustomer = ref('')

const chartData = ref({})

const yearTotal = computed(() => (chartData.value.chart_month_values || []).reduce((sum, value) => sum + Number(value || 0), 0))
const threeYearCount = computed(() => (chartData.value.chart_three_years || []).length)
const threeYearTotal = computed(() => (chartData.value.chart_three_years || []).reduce(
  (sum, item) => sum + (item.values || []).reduce((s, value) => s + Number(value || 0), 0), 0))
const topRepairmanName = computed(() => (chartData.value.chart_repairman_labels || [])[0] || '')
const topRepairmanShare = computed(() => {
  const total = (chartData.value.chart_repairman_values || []).reduce((sum, value) => sum + Number(value || 0), 0)
  return total ? Math.round((Number((chartData.value.chart_repairman_values || [])[0] || 0) / total) * 100) : 0
})
const topRepairmanSubtitle = computed(() => topRepairmanName.value
  ? `${topRepairmanName.value} · 本月维修数量占比`
  : '本月暂无维修人员数据')

const monthOption = computed(() => {
  const colors = pickColors((chartData.value.chart_month_values || []).length)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 20, right: 15, top: 28, bottom: 20, containLabel: true },
    xAxis: { type: 'category', data: chartData.value.chart_months || [], axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
    series: [{
      type: 'bar',
      data: (chartData.value.chart_month_values || []).map((v, idx) => ({
        value: v,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
      })),
      barMaxWidth: 26,
    }]
  }
})

const threeYearOption = computed(() => {
  const years = chartData.value.chart_three_years || []
  const colors = pickColors(years.length)
  return {
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0, textStyle: { fontSize: 11 } },
    grid: { left: 20, right: 15, top: 28, bottom: 30, containLabel: true },
    xAxis: { type: 'category', data: chartData.value.chart_months || [], axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
    series: years.map((item, i) => ({
      name: String(item.year),
      type: 'line',
      smooth: true,
      data: item.values,
      itemStyle: { color: colors[i % colors.length] },
      lineStyle: { width: 3 },
      symbolSize: 6
    }))
  }
})

const pieOption = computed(() => {
  const labels = chartData.value.chart_repairman_labels || []
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: {
      type: 'scroll',
      orient: 'horizontal',
      bottom: 0,
      textStyle: { fontSize: 11 },
      pageIconColor: '#aaa',
      pageInactiveIconColor: '#ddd',
      pageIconSize: 12
    },
    color: pickColors(labels.length),
    series: [{
      type: 'pie',
      radius: ['40%', '66%'],
      center: ['50%', '43%'],
      data: labels.map((name, i) => ({
        name,
        value: (chartData.value.chart_repairman_values || [])[i] || 0
      })),
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 }
    }]
  }
})

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (dateRange.value?.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (keyword.value) params.keyword = keyword.value
    if (searchCustomer.value) params.customer_name = searchCustomer.value
    const data = await request.get('/servicedetail/', { params })
    list.value = (data.results || data).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = data.count || list.value.length
  } finally {
    loading.value = false
  }
}

const fetchCharts = async () => {
  try {
    chartData.value = await request.get('/servicedetail/charts/')
  } catch {}
}

const onSearch = () => { page.value = 1; fetchList() }
const resetFilter = () => {
  dateRange.value = []
  keyword.value = ''
  searchCustomer.value = ''
  page.value = 1
  fetchList()
}
const exportData = () => {
  const params = {}
  if (dateRange.value?.length === 2) {
    params.start_date = dateRange.value[0]
    params.end_date = dateRange.value[1]
  }
  if (keyword.value) params.keyword = keyword.value
  if (searchCustomer.value) params.customer_name = searchCustomer.value
  return download('/servicedetail/export/', params, 'servicedetail_data.xlsx')
}

const openAdd = () => { if (!requirePerm(['servicedetail_add'], '新增维修记录')) return; router.push('/servicedetail/new') }
const openEdit = (row) => { if (!requirePerm(['servicedetail_edit'], '编辑维修记录')) return; router.push(`/servicedetail/edit/${row.id}`) }
const handleDelete = async (row) => {
  if (!requirePerm(['servicedetail_delete'], '删除维修记录')) return
  try {
    await ElMessageBox.confirm('确定删除该维修记录吗？删除后不可恢复。', '删除确认', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  } catch { return }
  try {
    await request.delete(`/servicedetail/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}
const openBatchAdd = () => { if (!requirePerm(['servicedetail_add', 'servicedetail_batch_add'], '批量维修登记')) return; router.push({ path: '/servicedetail/new', query: { batch: '1' } }) }
const openKnowledge = () => { if (!requirePerm(['servicedetail_add', 'servicedetail_knowledge'], '维修知识库')) return; router.push({ path: '/servicedetail/new', query: { knowledge: '1' } }) }

onMounted(() => {
  fetchList()
  fetchCharts()
})
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; }
.spacer { flex: 1; }
.stat-text { color: #4a5a6a; font-size: 13px; }
.insight-row { margin-bottom: 12px; }
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.record-card { margin-bottom: 12px; }
.record-card :deep(.el-card__header) { padding: 10px 14px; }
.record-head { display: flex; align-items: center; justify-content: space-between; }
.record-number { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: #1a2533; }
.detail-row { display: flex; padding: 8px 14px; border-bottom: 1px solid #ebeef5; font-size: 13px; }
.detail-row:last-child { border-bottom: none; }
.detail-label { width: 100px; flex-shrink: 0; color: #909399; font-weight: 600; }
.detail-value { flex: 1; color: var(--text-main); line-height: 1.6; }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.batch-hint { margin-top: 8px; color: #4a5a6a; font-size: 13px; }
.kb-search { margin-bottom: 12px; }
.kb-summary { margin-bottom: 12px; }
.kb-col-title { margin: 0 0 8px; color: #0078e0; font-size: 13px; font-weight: 700; }
.kb-item { display: flex; align-items: flex-start; gap: 8px; padding: 8px 10px; border-radius: 6px; background: #f4f6f9; margin-bottom: 6px; font-size: 13px; color: #1a2533; line-height: 1.5; }
.kb-case { border: 1px solid #eaf5ff; border-radius: 8px; padding: 12px 14px; margin-bottom: 10px; background: #fff; }
.kb-case-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; color: #1a2533; font-weight: 700; font-size: 13px; }
.kb-field { font-size: 13px; color: #1a2533; line-height: 1.6; margin-bottom: 5px; }
.kb-field b { color: #4a5a6a; }
.kb-meta { color: #8a97a5; font-size: 12px; }
</style>
