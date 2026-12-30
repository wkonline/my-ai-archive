<template>
  <div>
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd">
          <el-icon><Plus /></el-icon>&nbsp;新增报价单
        </el-button>
        <span class="spacer"></span>
        <el-button size="small" class="btn-filter" @click="filterVisible = !filterVisible">
          {{ filterVisible ? '收起' : '展开' }}
          <el-icon><ArrowUp v-if="filterVisible" /><ArrowDown v-else /></el-icon>
        </el-button>
      </div>
      <el-collapse-transition>
        <el-form v-show="filterVisible" inline class="search-form">
          <el-form-item label="日期范围">
            <el-date-picker
              v-model="searchRange"
              type="daterange"
              value-format="YYYY-MM-DD"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              style="width:260px"
              @change="fetchList"
            />
          </el-form-item>
          <el-form-item label="客户名称">
            <el-input
              v-model="searchCustomer"
              placeholder="请输入客户名称"
              clearable
              style="width:220px"
              @keyup.enter="fetchList"
            />
          </el-form-item>
          <el-form-item>
            <el-button @click="fetchList"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
            <el-button @click="resetSearch"><el-icon><Refresh /></el-icon>&nbsp;重置</el-button>
          </el-form-item>
        </el-form>
      </el-collapse-transition>
    </el-card>

    <el-card shadow="never">
      <el-table :data="list" stripe border v-loading="loading" row-key="id">
        <el-table-column type="expand" width="42">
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
                <el-table-column prop="productcategory_name" label="产品名称" min-width="140" show-overflow-tooltip />
                <el-table-column prop="product_model" label="产品型号" min-width="150" show-overflow-tooltip />
                <el-table-column prop="service_type_display" label="服务类型" width="100" align="center" />
                <el-table-column prop="quantity" label="数量" width="80" align="right" />
                <el-table-column prop="unit" label="单位" width="70" align="center" />
                <el-table-column label="单价" width="110" align="right">
                  <template #default="{ row: item }">¥{{ money(item.unit_price) }}</template>
                </el-table-column>
                <el-table-column label="金额" width="120" align="right">
                  <template #default="{ row: item }">
                    <span class="amount-cell">¥{{ money(item.amount) }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="remark" label="备注" min-width="140" show-overflow-tooltip />
              </el-table>
              <div v-else class="empty-detail">暂无产品明细</div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="date" label="日期" width="110" align="center" />
        <el-table-column prop="customer_name" label="客户名称" min-width="220" show-overflow-tooltip />
        <el-table-column prop="item_count" label="产品项数" width="90" align="center" />
        <el-table-column prop="total_quantity" label="总数量" width="90" align="right" />
        <el-table-column label="报价金额" width="130" align="right">
          <template #default="{ row }">
            <span class="total-amount">¥{{ money(row.total_amount) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" class-name="op-cell" width="500" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-button class="op-btn op-generate" size="small" :loading="generatingId === row.id" @click="generatePdf(row)">
              <el-icon><Document /></el-icon>&nbsp;生成报价单
            </el-button>
            <el-button class="op-btn op-contract" size="small" :loading="generatingContractId === row.id" @click="generateContract(row)">
              <el-icon><Download /></el-icon>&nbsp;合同PDF
            </el-button>
            <el-button class="op-btn op-transfer" size="small" @click="convertToContract(row)">
              <el-icon><DocumentAdd /></el-icon>&nbsp;转合同
            </el-button>
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)">
              <el-icon><Edit /></el-icon>&nbsp;编辑
            </el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)">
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
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Plus, Search, Refresh, ArrowDown, ArrowUp, Document, DocumentAdd, Download, Edit, Delete,
} from '@element-plus/icons-vue'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'
import { download } from '../../utils/download'
import { useSystemSettingStore } from '../../stores/systemSetting'

const router = useRouter()
const settingStore = useSystemSettingStore()
const page_size = computed(() => settingStore.pageSize)

const list = ref([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const generatingId = ref(null)
const generatingContractId = ref(null)
const filterVisible = ref(true)
const searchRange = ref(null)
const searchCustomer = ref('')

const money = (value) => Number(value || 0).toLocaleString('zh-CN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (searchRange.value?.length === 2) {
      params.start_date = searchRange.value[0]
      params.end_date = searchRange.value[1]
    }
    if (searchCustomer.value.trim()) params.customer_name = searchCustomer.value.trim()
    const data = await request.get('/quotation/', { params })
    list.value = data.results || data || []
    total.value = data.count || 0
  } finally {
    loading.value = false
  }
}

const resetSearch = () => {
  searchRange.value = null
  searchCustomer.value = ''
  page.value = 1
  fetchList()
}

const openAdd = () => {
  if (!requirePerm(['quotation_add'], '新增报价单')) return
  router.push('/quotation/new')
}

const openEdit = (row) => {
  if (!requirePerm(['quotation_edit'], '编辑报价单')) return
  router.push(`/quotation/edit/${row.id}`)
}

const convertToContract = (row) => {
  if (!requirePerm(['contract_add', 'contract_create'], '转新增合同')) return
  if (Number(row.item_count) === 0) {
    ElMessage.warning('该报价单没有产品明细，无法转合同')
    return
  }
  router.push({ path: '/contract/new', query: { quotation: row.id } })
}

const handleDelete = async (row) => {
  if (!requirePerm(['quotation_delete'], '删除报价单')) return
  await ElMessageBox.confirm(
    `确认删除 ${row.customer_name || '该客户'} 的报价单吗？删除后不可恢复。`,
    '删除确认',
    { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
  )
  await request.delete(`/quotation/${row.id}/`)
  ElMessage.success('删除成功')
  fetchList()
}

const generateContract = async (row) => {
  if (!requirePerm(['quotation_list'], '生成合同')) return
  generatingContractId.value = row.id
  try {
    const now = new Date()
    const stamp = [
      now.getFullYear(),
      String(now.getMonth() + 1).padStart(2, '0'),
      String(now.getDate()).padStart(2, '0'),
      String(now.getHours()).padStart(2, '0'),
      String(now.getMinutes()).padStart(2, '0'),
    ].join('')
    await download(
      `/quotation/${row.id}/sales-contract/`,
      {},
      `${stamp}${row.customer_name || '客户'}.pdf`,
      { saveAs: true },
    )
  } finally {
    generatingContractId.value = null
  }
}

const generatePdf = async (row) => {
  if (!requirePerm(['quotation_list'], '生成报价单')) return
  generatingId.value = row.id
  try {
    const now = new Date()
    const stamp = [
      now.getFullYear(),
      String(now.getMonth() + 1).padStart(2, '0'),
      String(now.getDate()).padStart(2, '0'),
      String(now.getHours()).padStart(2, '0'),
      String(now.getMinutes()).padStart(2, '0'),
    ].join('')
    await download(
      `/quotation/${row.id}/pdf/`,
      {},
      `${stamp}${row.customer_name || '客户'}.pdf`,
      { saveAs: true },
    )
  } finally {
    generatingId.value = null
  }
}

onMounted(fetchList)
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 10px; }
.spacer { flex: 1; }
.search-form { margin-top: 12px; }
.btn-add, .btn-filter { display: inline-flex; align-items: center; font-weight: 500; }
.btn-add { background: linear-gradient(135deg, #0078e0, #004a99); border-color: #005cc5; color: #fff; }
.btn-add:hover { background: linear-gradient(135deg, #60a5fa, #005cc5); border-color: #0078e0; color: #fff; }
.btn-filter { background: #f4f6f8; border-color: #dcdfe6; color: #606266; }
.btn-filter:hover { background: #eef2f7; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.expand-wrap { padding: 10px 18px 14px; background: #fafcff; }
.detail-table { width: 100%; }
.empty-detail { padding: 14px; color: #909399; font-size: 12px; text-align: center; }
.total-amount { font-weight: 700; color: #f56c6c; }
.amount-cell { font-weight: 600; color: #0078e0; }
.op-btn {
  display: inline-flex; align-items: center; gap: 2px;
  border-radius: 6px; font-size: 12px !important; line-height: 1;
}
.op-btn + .op-btn { margin-left: 4px; }
.op-generate { color: #0078e0; border-color: #7cc4f7; background: #eaf5ff; }
.op-generate:hover { background: #0078e0; color: #fff; border-color: #0078e0; }
.op-contract { color: #059669; border-color: #6ee7b7; background: #ecfdf5; }
.op-contract:hover { background: #059669; color: #fff; border-color: #059669; }
.op-transfer { color: #7c3aed; border-color: #c4b5fd; background: #f5f3ff; }
.op-transfer:hover { background: #7c3aed; color: #fff; border-color: #7c3aed; }
.op-edit { color: #f59e0b; border-color: #fcd34d; background: #fffbeb; }
.op-edit:hover { background: #f59e0b; color: #fff; border-color: #f59e0b; }
.op-delete { color: #f56c6c; border-color: #fbc4c4; background: #fef0f0; }
.op-delete:hover { background: #f56c6c; color: #fff; border-color: #f56c6c; }
:deep(.el-table) { font-size: 12px; }
:deep(.el-table th.el-table__cell) { font-size: 12px; font-weight: 600; }
:deep(.el-table td.el-table__cell) { font-size: 12px; }
:deep(.el-table .cell) { font-size: 12px; }
</style>
