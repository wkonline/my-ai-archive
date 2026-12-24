<template>
  <div class="product-page">
    <div class="page-head">
      <div>
        <h2>产品管理</h2>
        <p class="page-subtitle">统一维护产品型号、产品图片与产品分类</p>
      </div>
      <div class="page-actions">
        <el-button
          v-if="activeTab === 'product' && canAddProducts"
          class="btn-add"
          @click="openAdd"
        >
          <el-icon><Plus /></el-icon>&nbsp;新增型号
        </el-button>
        <el-button
          v-else-if="activeTab === 'category' && canAddCategories"
          class="btn-add"
          @click="categoryPanel?.openCreate()"
        >
          <el-icon><Plus /></el-icon>&nbsp;新建分类
        </el-button>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="module-tabs" @tab-change="onTabChange">
      <el-tab-pane v-if="canViewProducts" name="product">
        <template #label>
          <span class="tab-label"><el-icon><Goods /></el-icon>&nbsp;产品型号</span>
        </template>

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
          <el-col :span="8"><el-card shadow="hover" class="stat-card"><div class="stat-value">{{ stats.total || 0 }}</div><div class="stat-label">产品总数</div></el-card></el-col>
          <el-col :span="8"><el-card shadow="hover" class="stat-card"><div class="stat-value" style="color:#0078e0">{{ Object.keys(stats.by_category || {}).length }}</div><div class="stat-label">已使用分类</div></el-card></el-col>
          <el-col :span="8"><el-card shadow="hover" class="stat-card"><div class="stat-value" style="color:#67c23a">{{ total }}</div><div class="stat-label">当前筛选结果</div></el-card></el-col>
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
            <el-table-column label="图片" width="96" align="center">
              <template #default="{ row }">
                <el-button
                  v-if="row.images && row.images.length"
                  link
                  type="primary"
                  size="small"
                  class="list-image-link"
                  @click="openImages(row)"
                >
                  查看<template v-if="row.images.length > 1"> ({{ row.images.length }})</template>
                </el-button>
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
      </el-tab-pane>

      <el-tab-pane v-if="canViewCategories" name="category">
        <template #label>
          <span class="tab-label"><el-icon><Files /></el-icon>&nbsp;产品分类</span>
        </template>
        <ProductCategoryPanel ref="categoryPanel" @changed="handleCategoryChanged" />
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="imageDialogVisible" :title="imageDialogTitle" width="760px" destroy-on-close class="image-dialog">
      <div v-if="imageDialogImages.length" class="image-viewer">
        <el-button class="viewer-arrow" :disabled="imageIndex <= 0" circle @click="prevImage">
          <el-icon><ArrowLeft /></el-icon>
        </el-button>
        <div class="viewer-main">
          <el-image :src="mediaUrl(imageDialogImages[imageIndex].url)" fit="contain" class="viewer-image" />
          <div class="viewer-count">{{ imageIndex + 1 }} / {{ imageDialogImages.length }}</div>
        </div>
        <el-button class="viewer-arrow" :disabled="imageIndex >= imageDialogImages.length - 1" circle @click="nextImage">
          <el-icon><ArrowRight /></el-icon>
        </el-button>
      </div>
      <div class="viewer-thumbs">
        <el-image
          v-for="(img, i) in imageDialogImages"
          :key="img.id"
          :src="mediaUrl(img.url)"
          fit="cover"
          class="viewer-thumb"
          :class="{ active: i === imageIndex }"
          @click="imageIndex = i"
        />
      </div>
    </el-dialog>
  </div>
</template>
<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Plus, Search, List, Edit, Delete, Refresh, ArrowLeft, ArrowRight, Goods, Files,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../api/request'
import { useSystemSettingStore } from '../../stores/systemSetting'
import { hasPerm, requirePerm } from '../../utils/perm'
import { mediaUrl } from '../../utils/media'
import ProductCategoryPanel from './ProductCategoryPanel.vue'

const route = useRoute()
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
const imageDialogVisible = ref(false)
const imageDialogImages = ref([])
const imageDialogTitle = ref('')
const imageIndex = ref(0)
const categoryPanel = ref()

const canViewProducts = computed(() => hasPerm('product_list'))
const canViewCategories = computed(() => hasPerm('productcategory_list'))
const canAddProducts = computed(() => hasPerm('product_add'))
const canAddCategories = computed(() => hasPerm('productcategory_add'))
const activeTab = ref(
  route.query.tab === 'category'
    ? (canViewCategories.value ? 'category' : 'product')
    : (canViewProducts.value ? 'product' : 'category'),
)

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
    stats.value = await request.get('/product/stats/')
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

const onTabChange = (name) => {
  const query = { ...route.query }
  delete query.action
  delete query.edit
  if (name === 'category') query.tab = 'category'
  else delete query.tab
  router.replace({ path: '/product', query })
}

const handleCategoryChanged = () => {
  if (!canViewProducts.value) return
  fetchOptions()
  fetchStats()
}

const handleRouteAction = async () => {
  if (activeTab.value !== 'category' || !categoryPanel.value) return
  await nextTick()
  if (route.query.action === 'new') categoryPanel.value.openCreate()
  else if (route.query.edit) categoryPanel.value.openEditById(Number(route.query.edit))
}

const openImages = (row) => {
  const images = row.images || []
  if (!images.length) return
  imageDialogImages.value = images
  imageIndex.value = 0
  imageDialogTitle.value = `${row.model || '产品'} 图片`
  imageDialogVisible.value = true
}
const prevImage = () => { if (imageIndex.value > 0) imageIndex.value-- }
const nextImage = () => {
  if (imageIndex.value < imageDialogImages.value.length - 1) imageIndex.value++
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

onMounted(() => {
  if (canViewProducts.value) {
    fetchOptions()
    fetchList()
    fetchStats()
  }
  handleRouteAction()
})
</script>
<style scoped>
.page-subtitle { margin: 4px 0 0; font-size: 13px; color: #909399; }
.module-tabs :deep(.el-tabs__header) { margin-bottom: 12px; }
.tab-label { display: inline-flex; align-items: center; }
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.stats-row { margin-bottom: 12px; }
.stat-card { text-align: center; }
.stat-value { font-size: 24px; font-weight: 700; color: #0078e0; }
.stat-label { font-size: 12px; color: #909399; margin-top: 4px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.list-image-link { padding: 0; font-size: 12px; line-height: 1.2; }
.list-thumb-empty { color: #c0c4cc; }
.image-viewer { display: flex; align-items: center; gap: 12px; }
.viewer-arrow { flex: 0 0 auto; }
.viewer-main { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.viewer-image { width: 100%; height: 60vh; max-height: 520px; background: #f5f7fa; border-radius: 8px; }
.viewer-count { font-size: 12px; color: #909399; }
.viewer-thumbs { display: flex; gap: 8px; justify-content: center; margin-top: 14px; flex-wrap: wrap; }
.viewer-thumb { width: 56px; height: 56px; border-radius: 6px; border: 2px solid transparent; cursor: pointer; }
.viewer-thumb.active { border-color: #0078e0; }
:global(.image-dialog) { max-width: 94vw; }
</style>
