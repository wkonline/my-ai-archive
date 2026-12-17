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
        <el-table-column label="序号" width="64" align="center">
          <template #default="{ $index }">
            {{ (page - 1) * page_size + $index + 1 }}
          </template>
        </el-table-column>
        <el-table-column
          prop="project_number"
          label="项目号"
          min-width="170"
          show-overflow-tooltip
        />
        <el-table-column
          prop="product_name"
          label="产品名称"
          min-width="150"
          show-overflow-tooltip
        />
        <el-table-column
          prop="product_model"
          label="产品型号"
          min-width="150"
          show-overflow-tooltip
        />
        <el-table-column
          prop="content"
          label="备注"
          min-width="260"
          show-overflow-tooltip
        >
          <template #default="{ row }">
            <span :class="{ muted: !row.content }">{{ row.content || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="order_number" label="订单号" width="120" align="center" />
        <el-table-column prop="factory_date" label="出厂日期" width="120" align="center" />
        <el-table-column
          label="操作"
          class-name="op-cell"
          width="380"
          fixed="right"
          align="center"
          :show-overflow-tooltip="false"
        >
          <template #default="{ row }">
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)">
              <el-icon><Edit /></el-icon>&nbsp;编辑
            </el-button>
            <el-button
              class="op-btn op-reset"
              size="small"
              :loading="regeneratingId === row.id"
              title="重新生成铭牌 PDF"
              @click="handleRegenerate(row)"
            >
              <el-icon><Refresh /></el-icon>&nbsp;重新生成
            </el-button>
            <el-dropdown
              trigger="click"
              :disabled="packingId === row.id"
              @command="(command) => handlePacking(row, command)"
            >
              <el-button
                class="op-btn"
                size="small"
                :loading="packingId === row.id"
              >
                <el-icon><Box /></el-icon>&nbsp;生成资料
                <el-icon class="dropdown-arrow"><ArrowDown /></el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="accessory">附件装箱清单</el-dropdown-item>
                  <el-dropdown-item command="task">附件生产任务单</el-dropdown-item>
                  <el-dropdown-item command="power">电源装箱清单</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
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
import { Plus, Search, List, Edit, Delete, Refresh, Box, ArrowDown } from '@element-plus/icons-vue'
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

const regeneratingId = ref(null)
const handleRegenerate = async (row) => {
  if (!requirePerm(['projectnameplate_edit'], '重新生成项目铭牌')) return
  regeneratingId.value = row.id
  try {
    const data = await request.post(
      `/project-nameplate/${row.id}/generate-pdf/`)
    const pdf = data.pdf
    if (pdf?.generated) {
      ElMessage.success(
        `重新生成成功，铭牌 PDF 已更新（${pdf.pages || 1} 页）`)
    } else if (pdf?.error) {
      ElMessage.warning(`重新生成失败：${pdf.error}`)
    } else {
      ElMessage.success('重新生成成功')
    }
  } finally {
    regeneratingId.value = null
  }
}

const packingId = ref(null)
const handlePacking = async (row, kind) => {
  if (!requirePerm(['projectnameplate_edit'], '生成资料')) return
  packingId.value = row.id
  try {
    if (kind === 'accessory') {
      const data = await request.post(
        `/project-nameplate/${row.id}/generate-accessory-packing/`)
      const packing = data.packing
      if (packing?.generated) {
        ElMessage.success('附件装箱清单已生成')
      } else {
        ElMessage.warning(packing?.error || '附件装箱清单生成失败：未知错误')
      }
      return
    }
    if (kind === 'task') {
      const data = await request.post(
        `/project-nameplate/${row.id}/generate-accessory-task/`)
      const task = data.task
      if (task?.generated) {
        ElMessage.success('附件生产任务单已生成')
      } else {
        ElMessage.warning(task?.error || '附件生产任务单生成失败：未知错误')
      }
      return
    }
    const data = await request.post(
      `/project-nameplate/${row.id}/generate-power-packing/`)
    const packing = data.packing
    if (packing?.generated) {
      ElMessage.success('电源装箱清单已生成')
    } else {
      ElMessage.warning(packing?.error || '电源装箱清单生成失败：未知错误')
    }
  } finally {
    packingId.value = null
  }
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
.dropdown-arrow { margin-left: 2px; }
</style>
