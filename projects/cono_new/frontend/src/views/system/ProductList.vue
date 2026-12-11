<template>
  <div>
    <div class="page-head">
      <h2>产品管理</h2>
      <div class="page-actions">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增型号</el-button>
      </div>
    </div>

    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title"><el-icon><Search /></el-icon> 检索条件</span>
          <el-link type="primary" :underline="false" @click="resetFilter"><el-icon><Refresh /></el-icon>&nbsp;清空条件</el-link>
        </div>
      </template>
      <div class="filter-body">
        <el-form inline @submit.prevent="onSearch">
          <el-form-item label="产品名称">
            <el-select v-model="filterCategory" placeholder="全部分类" clearable filterable style="width:190px">
              <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="仓库">
            <el-select v-model="filterWarehouse" placeholder="全部仓库" clearable filterable style="width:160px">
              <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
            </el-select>
          </el-form-item>
          <el-form-item label="型号/描述">
            <el-input v-model="search" placeholder="产品型号或描述关键词" clearable style="width:200px" @keyup.enter="onSearch" @clear="onSearch" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-card>

    <el-row :gutter="12" class="stats-row">
      <el-col :span="12"><el-card shadow="hover" class="stat-card"><div class="stat-value">{{ stats.total || 0 }}</div><div class="stat-label">产品总数</div></el-card></el-col>
      <el-col :span="12"><el-card shadow="hover" class="stat-card"><div class="stat-value" style="color:#0078e0">{{ Object.keys(stats.by_category || {}).length }}</div><div class="stat-label">分类数</div></el-card></el-col>
    </el-row>
    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 产品型号列表</span>
      </template>
      <el-table :data="list" stripe border v-loading="loading">
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="category_name" label="产品名称" min-width="140" show-overflow-tooltip />
        <el-table-column prop="model" label="产品型号" min-width="130" show-overflow-tooltip />
        <el-table-column prop="warehouse_name" label="仓库" min-width="110" />
        <el-table-column prop="description" label="产品描述" min-width="180" show-overflow-tooltip />
        <el-table-column label="图片" width="84" align="center">
          <template #default="{ row }">
            <el-image
              v-if="row.images && row.images.length"
              :src="row.images[0].url"
              :preview-src-list="row.images.map(i => i.url)"
              fit="cover"
              class="list-thumb"
              preview-teleported
            />
            <span v-else class="list-thumb-empty">—</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" class-name="op-cell" width="150" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }"><el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-row">
        <el-pagination v-model:current-page="page" :page-size="page_size" :total="total" layout="total, prev, pager, next" @current-change="fetchList" />
      </div>
    </el-card>
  </div>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Search, List, Edit, Delete, Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../api/request'
import { useSystemSettingStore } from '../../stores/systemSetting'
import { requirePerm } from '../../utils/perm'

const router = useRouter()
const settingStore = useSystemSettingStore()
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const search = ref('')
const filterCategory = ref(null)
const filterWarehouse = ref(null)
const categories = ref([])
const warehouses = ref([])
const stats = ref({})
const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (search.value) params.keyword = search.value
    if (filterCategory.value) params.productcategory = filterCategory.value
    if (filterWarehouse.value) params.warehouse = filterWarehouse.value
    const data = await request.get('/product/', { params })
    list.value = (data.results || data).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = data.count || list.value.length
  } finally { loading.value = false }
}

const fetchStats = async () => {
  try {
    const s2 = await request.get('/product/stats/')
    stats.value = s2
  } catch {}
}

const fetchOptions = async () => {
  try {
    const [c, w] = await Promise.all([
      request.get('/productcategory/?page_size=500', { silent: true }),
      request.get('/warehouse/?page_size=500', { silent: true }),
    ])
    categories.value = c.results || c || []
    warehouses.value = w.results || w || []
  } catch {}
}

const onSearch = () => { page.value = 1; fetchList() }
const resetFilter = () => {
  search.value = ''
  filterCategory.value = null
  filterWarehouse.value = null
  onSearch()
}
const openAdd = () => { if (!requirePerm(['product_add'], '新增产品')) return; router.push('/product/new') }
const openEdit = (row) => { if (!requirePerm(['product_edit'], '编辑产品')) return; router.push(`/product/edit/${row.id}`) }
const handleDelete = async (row) => {
  if (!requirePerm(['product_delete'], '删除产品')) return
  try {
    await ElMessageBox.confirm('确定删除该产品吗？删除后不可恢复。', '删除确认', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  } catch { return }
  try {
    await request.delete(`/product/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList(); fetchStats()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

onMounted(() => { fetchList(); fetchStats(); fetchOptions() })
</script>
<style scoped>
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.stats-row { margin-bottom: 12px; }
.stat-card { text-align: center; }
.stat-value { font-size: 24px; font-weight: 700; color: #0078e0; }
.stat-label { font-size: 12px; color: #909399; margin-top: 4px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.list-thumb { width: 40px; height: 40px; border-radius: 6px; border: 1px solid #e4e7ed; }
.list-thumb-empty { color: #c0c4cc; }
</style>
