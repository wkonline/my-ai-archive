<template>
  <div>

    <!-- 业务洞察 -->
    <el-row :gutter="12" class="insight-row">
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="年度发货趋势"
          :value="stats.total_qty || 0"
          unit="台/件"
          :subtitle="`本年度累计发货单 ${stats.delivery_count || 0} 张 · 本年度分月发货量`"
          :badge="`${new Date().getFullYear()} 年度`"
          :icon="TrendCharts"
        >
          <BaseChart :option="monthChartOption" height="220px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="客户发货量 Top5"
          :value="topCustomerValue"
          unit="台/件"
          :subtitle="topCustomerSubtitle"
          badge="客户排名"
          :icon="User"
        >
          <BaseChart :option="topCustomerChartOption" height="220px" />
        </InsightCard>
      </el-col>
      <el-col :xs="24" :sm="24" :md="8">
        <InsightCard
          title="产品分类发货结构"
          :value="topCategoryShare"
          unit="%"
          :subtitle="topCategorySubtitle"
          badge="分类占比"
          :icon="PieChart"
        >
          <BaseChart :option="categoryChartOption" height="220px" />
        </InsightCard>
      </el-col>
    </el-row>

    <!-- 工具栏 -->
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增登记</el-button>
        <el-button v-if="canExport" class="btn-export" @click="exportData"><el-icon><Download /></el-icon>&nbsp;数据下载</el-button>
      </div>
    </el-card>

    <!-- 检索 -->
    <FilterCard @reset="resetFilter">
      <div class="filter-body">
        <el-form inline @submit.prevent="onSearch">
          <el-form-item label="日期范围">
            <el-date-picker v-model="dateRange" type="daterange" value-format="YYYY-MM-DD" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" style="width:260px" />
          </el-form-item>
          <el-form-item label="客户名称">
            <el-input v-model="customerName" placeholder="客户名称" clearable style="width:200px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item label="快捷筛选">
            <el-radio-group v-model="powerOnly" @change="onSearch">
              <el-radio-button :value="0">全部</el-radio-button>
              <el-radio-button :value="1">只看感应加热/斩波电源</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
          </el-form-item>
        </el-form>
      </div>
    </FilterCard>

    <!-- 列表 -->
    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 发货流水单</span>
        <span class="card-hint">点击左侧箭头查看发货产品</span>
      </template>
      <el-table :data="list" stripe border v-loading="loading" row-key="id">
        <el-table-column type="expand" width="42" fixed="left">
          <template #default="{ row }">
            <div class="expand-wrap">
              <el-table
                v-if="row.items && row.items.length"
                :data="row.items"
                size="small"
                border
                class="detail-table"
              >
                <el-table-column type="index" label="序号" width="60" align="center" />
                <el-table-column prop="productcategory" label="产品名称" min-width="180" show-overflow-tooltip />
                <el-table-column prop="product" label="产品型号" min-width="160" show-overflow-tooltip />
                <el-table-column prop="quantity" label="数量" width="80" align="center" />
                <el-table-column prop="unit" label="单位" width="70" align="center" />
              </el-table>
              <div v-else class="empty-detail">暂无发货产品</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="customer_name" label="客户名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="date" label="发货日期" width="105" align="center" />
        <el-table-column prop="contract_number" label="项目编号" min-width="155" show-overflow-tooltip />
        <el-table-column prop="total_quantity" label="发货数量" width="90" align="center" />
        <el-table-column prop="contact_person" label="收货人" min-width="95" show-overflow-tooltip />
        <el-table-column prop="phone" label="收货人联系电话" width="130" show-overflow-tooltip />
        <el-table-column prop="address" label="收货地址" min-width="160" show-overflow-tooltip />
        <el-table-column prop="delivery_man_name" label="发货人" min-width="95" />
        <el-table-column label="操作" class-name="op-cell" width="150" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-button class="op-btn op-edit" size="small" @click="openBatchEdit(row)">
              <el-icon><Edit /></el-icon>&nbsp;编辑
            </el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleBatchDelete(row)">
              <el-icon><Delete /></el-icon>&nbsp;删除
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

    <el-dialog v-model="batchDialog.visible" title="编辑发货批次" width="760px">
      <el-form label-width="90px">
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="发货日期" required>
              <el-date-picker v-model="batchDialog.form.date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收货人">
              <el-input v-model="batchDialog.form.receiver" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="联系电话">
              <el-input v-model="batchDialog.form.receiver_phone" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="收货地址">
              <el-input v-model="batchDialog.form.receiver_address" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <el-table :data="batchDialog.items" border size="small">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="productcategory" label="产品名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="product" label="产品型号" min-width="160" show-overflow-tooltip />
        <el-table-column label="发货数量" width="150" align="center">
          <template #default="{ row }">
            <el-input-number v-model="row.send" :min="1" :max="row.max_quantity" size="small" controls-position="right" style="width:120px" />
          </template>
        </el-table-column>
        <el-table-column prop="unit" label="单位" width="70" align="center" />
      </el-table>
      <template #footer>
        <el-button @click="batchDialog.visible = false">取消</el-button>
        <el-button type="primary" :loading="batchDialog.saving" @click="submitBatchEdit">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import FilterCard from '../../components/FilterCard.vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Download, Search, Refresh, TrendCharts, User, PieChart, List, Edit, Delete } from '@element-plus/icons-vue'
import BaseChart from '../../components/BaseChart.vue'
import InsightCard from '../../components/InsightCard.vue'
import { pickColors } from '../../components/chartColors'
import request from '../../api/request'
import { hasPerm, requirePerm } from '../../utils/perm'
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
const customerName = ref('')
const powerOnly = ref(0)
const stats = ref({})

const monthChartOption = computed(() => {
  const colors = pickColors((stats.value.values || []).length)
  return {
    tooltip: { trigger: 'axis' },
    grid: { left: 20, right: 15, top: 28, bottom: 20, containLabel: true },
    xAxis: { type: 'category', data: stats.value.months || [], axisLabel: { fontSize: 10 } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef3f8' } } },
    series: [{
      type: 'bar',
      data: (stats.value.values || []).map((v, idx) => ({
        value: v,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
      })),
      barMaxWidth: 30,
    }]
  }
})

const topCustomer = computed(() => (stats.value.top_customers || [])[0] || null)
const topCustomerValue = computed(() => Number(topCustomer.value?.value || 0))
const topCustomerSubtitle = computed(() => {
  if (!topCustomer.value) return '本年度暂无客户发货数据'
  const total = (stats.value.top_customers || []).reduce((sum, item) => sum + Number(item.value || 0), 0)
  const share = total ? Math.round((Number(topCustomer.value.value || 0) / total) * 100) : 0
  return `${topCustomer.value.name} · 前五占年度 ${share}%`
})
const topCategory = computed(() => (stats.value.product_categories || [])[0] || null)
const topCategoryShare = computed(() => {
  const total = (stats.value.product_categories || []).reduce((sum, item) => sum + Number(item.value || 0), 0)
  return total ? Math.round((Number(topCategory.value?.value || 0) / total) * 100) : 0
})
const topCategorySubtitle = computed(() => topCategory.value
  ? `${topCategory.value.name} · 本年度分类发货占比`
  : '本年度暂无产品分类数据')

const topCustomerChartOption = computed(() => {
  const data = stats.value.top_customers || []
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

const categoryChartOption = computed(() => {
  const data = stats.value.product_categories || []
  return {
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11 }, itemWidth: 12, itemHeight: 8 },
    series: [{
      type: 'pie',
      radius: ['38%', '64%'],
      center: ['50%', '43%'],
      data,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      color: pickColors(data.length),
    }]
  }
})

let listRequestId = 0
let statsRequestId = 0

const fetchList = async () => {
  const requestId = ++listRequestId
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (dateRange.value?.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (customerName.value) params.customer_name = customerName.value
    params.power_only = powerOnly.value ? 1 : 0
    const d = await request.get('/delivery/grouped/', { params })
    if (requestId !== listRequestId) return
    list.value = (d.results || d).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = d.count || list.value.length
  } finally {
    if (requestId === listRequestId) loading.value = false
  }
}

const fetchStats = async () => {
  const requestId = ++statsRequestId
  try {
    const params = { power_only: powerOnly.value ? 1 : 0 }
    const data = await request.get('/delivery/stats/', { params })
    if (requestId === statsRequestId) stats.value = data
  } catch {}
}

const onSearch = () => { page.value = 1; fetchList(); fetchStats() }
const resetFilter = () => {
  dateRange.value = []
  customerName.value = ''
  powerOnly.value = 0
  onSearch()
}
const canExport = computed(() => hasPerm('delivery_download_excel'))

const exportData = () => {
  if (!requirePerm(['delivery_download_excel'], '导出发货数据')) return
  const params = {}
  if (dateRange.value?.length === 2) {
    params.start_date = dateRange.value[0]
    params.end_date = dateRange.value[1]
  }
  if (customerName.value) params.customer_name = customerName.value
  params.power_only = powerOnly.value ? 1 : 0
  return download('/delivery/export/', params, 'delivery_data.xlsx')
}

const openAdd = () => { if (!requirePerm(['delivery_add'], '新增发货单')) return; router.push('/delivery/new') }

const batchDialog = reactive({
  visible: false, saving: false, ids: [],
  form: { date: '', receiver: '', receiver_phone: '', receiver_address: '' },
  items: [],
})

const batchIds = (row) => (row.items || []).map(item => item.id)

const openBatchEdit = async (row) => {
  if (!requirePerm(['delivery_edit'], '编辑发货批次')) return
  const ids = batchIds(row)
  if (!ids.length) { ElMessage.warning('该批次暂无发货产品'); return }
  try {
    const data = await request.get('/delivery/batch-detail/', {
      params: { ids: ids.join(',') },
    })
    batchDialog.ids = data.ids || ids
    Object.assign(batchDialog.form, {
      date: data.date || '',
      receiver: data.receiver || '',
      receiver_phone: data.receiver_phone || '',
      receiver_address: data.receiver_address || '',
    })
    batchDialog.items = (data.items || []).map(item => ({
      ...item, send: Number(item.quantity) || 0,
    }))
    batchDialog.visible = true
  } catch {}
}

const submitBatchEdit = async () => {
  if (!batchDialog.form.date) { ElMessage.warning('请选择发货日期'); return }
  if (batchDialog.items.some(item => Number(item.send) <= 0)) {
    ElMessage.warning('发货数量必须大于 0')
    return
  }
  batchDialog.saving = true
  try {
    await request.post('/delivery/batch-update/', {
      ids: batchDialog.ids,
      ...batchDialog.form,
      items: batchDialog.items.map(item => ({
        id: item.id, quantity: item.send,
      })),
    })
    ElMessage.success('保存成功')
    batchDialog.visible = false
    fetchList()
    fetchStats()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    batchDialog.saving = false
  }
}

const handleBatchDelete = async (row) => {
  if (!requirePerm(['delivery_delete'], '删除发货批次')) return
  const ids = batchIds(row)
  if (!ids.length) { ElMessage.warning('该批次暂无发货产品'); return }
  try {
    await ElMessageBox.confirm(
      `确认删除该发货批次的全部 ${ids.length} 条产品记录？`,
      '提示', { type: 'warning' })
    await request.post('/delivery/batch-delete/', { ids })
    ElMessage.success('删除成功')
    fetchList()
    fetchStats()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

onMounted(() => {
  powerOnly.value = 0
  fetchList()
  fetchStats()
})
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; }
.spacer { flex: 1; }
.insight-row { margin-bottom: 12px; }
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.expand-wrap { padding: 10px 18px 14px; background: #fafcff; }
.detail-table { width: 100%; }
.empty-detail { padding: 14px; color: #909399; font-size: 12px; text-align: center; }
.card-hint { margin-left: 8px; font-size: 12px; color: #909399; font-weight: normal; }
:deep(.el-table) { --el-table-fixed-left-column: none; }
:deep(.el-table .el-table-fixed-column--left.is-last-column::before) { box-shadow: none !important; }
.op-btn { display: inline-flex; align-items: center; gap: 2px; border-radius: 6px; font-size: 12px !important; line-height: 1; }
.op-btn + .op-btn { margin-left: 4px; }
.op-edit { color: #f59e0b; border-color: #fcd34d; background: #fffbeb; }
.op-edit:hover { background: #f59e0b; color: #fff; border-color: #f59e0b; }
.op-delete { color: #f56c6c; border-color: #fbc4c4; background: #fef0f0; }
.op-delete:hover { background: #f56c6c; color: #fff; border-color: #f56c6c; }
</style>
