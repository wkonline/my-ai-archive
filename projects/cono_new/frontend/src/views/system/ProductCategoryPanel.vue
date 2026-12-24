<template>
  <div>
    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title"><el-icon><Search /></el-icon> 查找分类</span>
          <span class="count-text">共 {{ total }} 个分类</span>
        </div>
      </template>
      <div class="filter-body">
        <el-form inline @submit.prevent="onSearch">
          <el-form-item label="分类名称/描述">
            <el-input
              v-model="search"
              placeholder="输入分类名称或描述关键词"
              clearable
              style="width:280px"
              @keyup.enter="onSearch"
              @clear="onSearch"
            />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
            <el-button @click="clearSearch"><el-icon><Refresh /></el-icon>&nbsp;清空</el-button>
          </el-form-item>
        </el-form>
        <div class="filter-tip">分类名称会出现在产品型号、售后维修、生产计划等下拉框中，删除前请先确认没有型号引用。</div>
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 产品分类列表</span>
      </template>
      <el-table :data="list" stripe border v-loading="loading">
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="name" label="分类名称" min-width="180" />
        <el-table-column prop="description" label="描述" min-width="300" show-overflow-tooltip />
        <el-table-column label="操作" class-name="op-cell" width="150" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }">
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && !list.length" description="暂无产品分类" />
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

    <el-dialog
      v-model="dialogVisible"
      :title="form.id ? '编辑产品分类' : '新建产品分类'"
      width="520px"
      destroy-on-close
      @closed="resetForm"
    >
      <el-form :model="form" ref="formRef" label-width="90px" @submit.prevent="handleSave">
        <el-form-item label="分类名称" required>
          <el-input v-model="form.name" maxlength="50" show-word-limit placeholder="请输入分类名称" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="选填" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Refresh, List, Edit, Delete } from '@element-plus/icons-vue'
import request from '../../api/request'
import { useSystemSettingStore } from '../../stores/systemSetting'
import { requirePerm } from '../../utils/perm'

const emit = defineEmits(['changed'])
const settingStore = useSystemSettingStore()
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const search = ref('')
const dialogVisible = ref(false)
const saving = ref(false)
const formRef = ref()
const form = reactive({ id: null, name: '', description: '' })

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (search.value.trim()) params.keyword = search.value.trim()
    const data = await request.get('/productcategory/', { params })
    list.value = (data.results || data).map((item, idx) => ({
      ...item,
      order_number: (page.value - 1) * page_size.value + idx + 1,
    }))
    total.value = data.count || list.value.length
  } finally {
    loading.value = false
  }
}

const onSearch = () => { page.value = 1; fetchList() }
const clearSearch = () => { search.value = ''; onSearch() }

const resetForm = () => {
  Object.assign(form, { id: null, name: '', description: '' })
}

const openCreate = () => {
  if (!requirePerm(['productcategory_add'], '新增产品分类')) return
  resetForm()
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

const openEdit = (row) => {
  if (!requirePerm(['productcategory_edit'], '编辑产品分类')) return
  Object.assign(form, {
    id: row.id,
    name: row.name || '',
    description: row.description || '',
  })
  dialogVisible.value = true
  nextTick(() => formRef.value?.clearValidate())
}

const openEditById = async (id) => {
  if (!id) return
  if (!requirePerm(['productcategory_edit'], '编辑产品分类')) return
  try {
    const data = await request.get(`/productcategory/${id}/`)
    openEdit(data)
  } catch { /* request 拦截器已提示错误 */ }
}

const handleSave = async () => {
  const name = form.name.trim()
  if (!name) { ElMessage.warning('请填写分类名称'); return }
  saving.value = true
  try {
    const payload = { name, description: form.description.trim() }
    if (form.id) await request.put(`/productcategory/${form.id}/`, payload)
    else await request.post('/productcategory/', payload)
    ElMessage.success('保存成功')
    dialogVisible.value = false
    emit('changed')
    await fetchList()
  } finally {
    saving.value = false
  }
}

const handleDelete = async (row) => {
  if (!requirePerm(['productcategory_delete'], '删除产品分类')) return
  try {
    await ElMessageBox.confirm(
      `确定删除分类「${row.name}」吗？删除后不可恢复。`,
      '删除确认',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch { return }
  try {
    await request.delete(`/productcategory/${row.id}/`)
    ElMessage.success('删除成功')
    if (list.value.length === 1 && page.value > 1) page.value -= 1
    emit('changed')
    await fetchList()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败，请确认该分类未被产品型号引用')
  }
}

defineExpose({ openCreate, openEditById })

onMounted(fetchList)
</script>

<style scoped>
.filter-card { margin-bottom: 12px; }
.filter-head { display: flex; align-items: center; justify-content: space-between; }
.filter-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.filter-body { padding-top: 4px; }
.filter-tip { color: #909399; font-size: 12px; line-height: 1.6; }
.count-text { color: #4a5a6a; font-size: 13px; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
</style>
