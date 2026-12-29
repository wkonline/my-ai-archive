<template>
  <div>
    <!-- 工具栏 -->
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增登记</el-button>
        <el-button class="btn-import" @click="openBatchAdd"><el-icon><List /></el-icon>&nbsp;批量登记</el-button>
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
            class="btn-generate"
            type="primary"
            :disabled="!selectedRows.length"
            title="选择同一客户的多行，同型号会自动合并数量"
            @click="generateRepairForm"
          >
            <el-icon><Document /></el-icon>&nbsp;生成返件单
          </el-button>
        </div>
      </div>
    </el-card>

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
          <el-form-item label="维修编号">
            <el-input v-model="serviceNumber" placeholder="维修编号" clearable style="width:180px" @keyup.enter="onSearch" />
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

    <!-- 列表 -->
    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 售后返件列表</span>
      </template>
      <el-table ref="tableRef" :data="list" stripe border v-loading="loading" row-key="id" @selection-change="onSelectionChange">
        <el-table-column type="selection" width="46" fixed />
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="customer_name" label="客户名称" width="300" show-overflow-tooltip fixed />
        <el-table-column prop="productcategory_name" label="产品名称" width="140" show-overflow-tooltip />
        <el-table-column prop="product_model" label="型号" width="140" show-overflow-tooltip />
        <el-table-column prop="service_number" label="维修编号" width="180">
          <template #default="{ row }">
            <el-link type="primary" :underline="false">{{ row.service_number }}</el-link>
          </template>
        </el-table-column>
        <el-table-column prop="user_name" label="发货人" width="95" />
        <el-table-column prop="date" label="发货时间" width="105" align="center" />
        <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
        <el-table-column label="操作" class-name="op-cell" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }"><el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && list.length === 0" description="暂无返件记录" />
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
import { Plus, Download, Search, Refresh, List, Edit, Delete, Document } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'
import { download, downloadPost } from '../../utils/download'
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
const serviceNumber = ref('')
const searchCustomer = ref('')
const selectedRows = ref([])
const tableRef = ref(null)
const allSelected = computed(() => list.value.length > 0 && selectedRows.value.length === list.value.length)

const fetchList = async () => {
  tableRef.value?.clearSelection()
  selectedRows.value = []
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (dateRange.value?.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }
    if (serviceNumber.value) params.service_number = serviceNumber.value
    if (searchCustomer.value) params.customer_name = searchCustomer.value
    const data = await request.get('/return-product/', { params })
    list.value = (data.results || data).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = data.count || list.value.length
  } finally {
    loading.value = false
  }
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

const nowStamp = () => {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}${pad(d.getHours())}${pad(d.getMinutes())}`
}

const generateRepairForm = async () => {
  if (!requirePerm(['return_product_list'], '生成返件单')) return
  if (!selectedRows.value.length) { ElMessage.warning('请先选择返件记录'); return }
  if (new Set(selectedRows.value.map(row => row.customer)).size > 1) {
    ElMessage.warning('请选择同一客户的返件记录')
    return
  }
  const customerName = selectedRows.value[0].customer_name || '售后维修返件单'
  await downloadPost(
    '/return-product/repair-form/',
    { ids: selectedRows.value.map(row => row.id) },
    `${nowStamp()}${customerName}.pdf`,
    { saveAs: true },
  )
}

const onSearch = () => { page.value = 1; fetchList() }
const resetFilter = () => {
  dateRange.value = []
  serviceNumber.value = ''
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
  if (serviceNumber.value) params.service_number = serviceNumber.value
  if (searchCustomer.value) params.customer_name = searchCustomer.value
  return download('/return-product/export/', params, 'return_product_data.xlsx')
}

const openAdd = () => { if (!requirePerm(['return_product_add'], '新增返件')) return; router.push('/return-product/new') }
const openEdit = (row) => { if (!requirePerm(['return_product_edit'], '编辑返件')) return; router.push(`/return-product/edit/${row.id}`) }
const handleDelete = async (row) => {
  if (!requirePerm(['return_product_delete'], '删除返件')) return
  try {
    await ElMessageBox.confirm('确定删除该返件记录吗？删除后不可恢复。', '删除确认', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  } catch { return }
  try {
    await request.delete(`/return-product/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

const openBatchAdd = () => { if (!requirePerm(['return_product_add', 'return_product_batch_add'], '批量返件登记')) return; router.push({ path: '/return-product/new', query: { batch: '1' } }) }

onMounted(fetchList)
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
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.batch-hint { margin-top: 8px; color: #4a5a6a; font-size: 13px; }
</style>
