<template>
  <div>
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd">
          <el-icon><Plus /></el-icon>&nbsp;新增项目铭牌
        </el-button>
        <span class="spacer"></span>
        <el-input
          v-model="search"
          placeholder="搜索项目号、产品名称或型号..."
          clearable
          style="width: 300px"
          @keyup.enter="onSearch"
        >
          <template #append>
            <el-button type="primary" @click="onSearch">
              <el-icon><Search /></el-icon>
            </el-button>
          </template>
        </el-input>
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 项目铭牌</span>
      </template>
      <el-table :data="list" stripe border v-loading="loading">
        <el-table-column label="序号" width="60" align="center">
          <template #default="{ $index }">
            {{ (page - 1) * page_size + $index + 1 }}
          </template>
        </el-table-column>
        <el-table-column prop="project_number" label="项目号" min-width="150" />
        <el-table-column prop="product_name" label="产品名称" min-width="140" />
        <el-table-column prop="product_model" label="产品型号" min-width="130" />
        <el-table-column prop="content" label="铭牌内容" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span :class="{ muted: !row.content }">{{ row.content || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="order_number" label="订单号" width="100" align="center" />
        <el-table-column prop="factory_date" label="出厂日期" width="110" align="center" />
        <el-table-column label="操作" width="150" fixed="right" align="center">
          <template #default="{ row }">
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
          layout="total, prev, pager, next"
          @current-change="fetchList"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Search, List, Edit, Delete } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../../api/request'
import { useSystemSettingStore } from '../../../stores/systemSetting'
import { requirePerm } from '../../../utils/perm'

const router = useRouter()
const settingStore = useSystemSettingStore()
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const search = ref('')

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (search.value) params.q = search.value
    const data = await request.get('/project-nameplate/', { params })
    list.value = data.results || data
    total.value = data.count ?? list.value.length
  } finally {
    loading.value = false
  }
}

const onSearch = () => {
  page.value = 1
  fetchList()
}

const openAdd = () => {
  if (!requirePerm(['projectnameplate_add'], '新增项目铭牌')) return
  router.push('/shipping-docs/new')
}

const openEdit = (row) => {
  if (!requirePerm(['projectnameplate_edit'], '编辑项目铭牌')) return
  router.push(`/shipping-docs/edit/${row.id}`)
}

const handleDelete = async (row) => {
  if (!requirePerm(['projectnameplate_delete'], '删除项目铭牌')) return
  try {
    await ElMessageBox.confirm(
      `确定删除「${row.project_number} / ${row.product_model}」的项目铭牌吗？`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch { return }
  try {
    await request.delete(`/project-nameplate/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
  } catch { /* 请求拦截器已提示错误 */ }
}

onMounted(fetchList)
</script>

<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; }
.spacer { flex: 1; }
.card-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.muted { color: #c0c4cc; }
</style>
