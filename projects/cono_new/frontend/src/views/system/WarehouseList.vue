<template>
  <div>
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新增仓库</el-button>
        <span class="spacer"></span>
        <el-input
          v-model="search"
          placeholder="搜索仓库名称或地址..."
          clearable
          style="width:280px"
          @keyup.enter="onSearch"
          @clear="onSearch"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
          <template #append><el-button type="primary" @click="onSearch">搜索</el-button></template>
        </el-input>
      </div>
      <div class="filter-tip">
        <el-icon><InfoFilled /></el-icon>
        <span>可按仓库名称或地址模糊搜索，输入后按回车键即可查询</span>
        <el-button v-if="search" link type="primary" size="small" @click="clearSearch">
          <el-icon><Refresh /></el-icon>&nbsp;清空条件
        </el-button>
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 仓库列表</span>
      </template>
      <el-table :data="list" stripe border v-loading="loading">
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="name" label="仓库名称" min-width="140" />
        <el-table-column prop="address" label="仓库地址" min-width="180" show-overflow-tooltip />
        <el-table-column label="操作" class-name="op-cell" width="150" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button><el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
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
import { Plus, Search, List, Edit, Delete, InfoFilled, Refresh } from '@element-plus/icons-vue'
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

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (search.value) params.search = search.value
    const data = await request.get('/warehouse/', { params })
    list.value = (data.results || data).map((item, idx) => ({ ...item, order_number: (page.value - 1) * page_size.value + idx + 1 }))
    total.value = data.count || list.value.length
  } finally { loading.value = false }
}

const onSearch = () => { page.value = 1; fetchList() }
const clearSearch = () => { search.value = ''; onSearch() }
const openAdd = () => { if (!requirePerm(['warehouse_add'], '新增仓库')) return; router.push('/warehouse/new') }
const openEdit = (row) => { if (!requirePerm(['warehouse_edit'], '编辑仓库')) return; router.push(`/warehouse/edit/${row.id}`) }

const handleDelete = async (row) => {
  if (!requirePerm(['warehouse_delete'], '删除仓库')) return
  try {
    await ElMessageBox.confirm(`确认删除该仓库？`, '提示', { type: 'warning' })
    await request.delete(`/warehouse/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('删除失败')
  }
}

onMounted(fetchList)
</script>
