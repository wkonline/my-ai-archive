<template>
  <div class="shipping-page">
    <div class="page-head">
      <div>
        <h2>发货资料</h2>
        <p class="page-sub">维护项目铭牌，生成铭牌 PDF 与装箱清单</p>
      </div>
      <div class="page-actions">
        <el-button :loading="loading" @click="fetchList">
          <el-icon><Refresh /></el-icon>&nbsp;刷新
        </el-button>
        <el-button type="primary" @click="openAdd">
          <el-icon><Plus /></el-icon>&nbsp;新增项目铭牌
        </el-button>
      </div>
    </div>

    <FilterCard :resettable="false">
      <div class="filter-row">
        <el-input
          v-model="search"
          placeholder="搜索项目号、产品名称、型号或订单号"
          clearable
          style="width: 360px"
          @keyup.enter="onSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button type="primary" @click="onSearch">查询</el-button>
        <el-button @click="resetSearch">清空</el-button>
        <span class="spacer"></span>
        <span class="record-count">共 {{ total }} 个项目铭牌</span>
      </div>
    </FilterCard>

    <el-card shadow="never" class="table-card">
      <el-table :data="list" stripe v-loading="loading">
        <el-table-column label="项目 / 产品" min-width="250">
          <template #default="{ row }">
            <div class="project-cell">
              <div class="project-line">
                <span class="project-number">{{ row.project_number || '—' }}</span>
                <el-tag
                  v-if="!row.label_available"
                  size="small"
                  type="warning"
                  effect="plain"
                >
                  缺铭牌库
                </el-tag>
              </div>
              <div class="project-product">
                {{ row.product_name || '—' }}
                <span v-if="row.product_model"> · {{ row.product_model }}</span>
              </div>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="电源输出" width="190">
          <template #default="{ row }">
            <div v-if="row.power || row.frequency" class="param-tags">
              <el-tag v-if="row.power" size="small" effect="plain">
                功率 {{ row.power }} kW
              </el-tag>
              <el-tag v-if="row.frequency" size="small" type="success" effect="plain">
                频率 {{ row.frequency }} kHz
              </el-tag>
            </div>
            <span v-else class="muted">—</span>
          </template>
        </el-table-column>

        <el-table-column prop="order_number" label="订单号" width="140" align="center">
          <template #default="{ row }">
            <span :class="{ muted: !row.order_number }">{{ row.order_number || '—' }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="factory_date" label="出厂日期" width="120" align="center">
          <template #default="{ row }">
            <span :class="{ muted: !row.factory_date }">{{ row.factory_date || '—' }}</span>
          </template>
        </el-table-column>

        <el-table-column label="备注" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span :class="{ muted: !row.content }">{{ row.content || '—' }}</span>
          </template>
        </el-table-column>

        <el-table-column
          label="操作"
          width="300"
          fixed="right"
          align="center"
          :show-overflow-tooltip="false"
        >
          <template #default="{ row }">
            <div class="action-row">
              <el-button class="op-btn op-edit" size="small" @click="openEdit(row)">
                <el-icon><Edit /></el-icon>&nbsp;编辑铭牌
              </el-button>
              <el-dropdown
                trigger="click"
                :disabled="packingId === row.id"
                @command="(command) => handlePacking(row, command)"
              >
                <el-button class="op-btn" size="small" :loading="packingId === row.id">
                  <el-icon><Box /></el-icon>&nbsp;生成单据
                  <el-icon class="dropdown-arrow"><ArrowDown /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item
                      v-for="action in NAMEPLATE_DOC_ACTIONS"
                      :key="action.kind"
                      :command="action.kind"
                    >
                      {{ action.title }}
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              <el-dropdown trigger="click" @command="(command) => handleMore(row, command)">
                <el-button class="op-btn op-more" size="small" circle title="更多操作">
                  <el-icon><MoreFilled /></el-icon>
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item
                      command="regenerate"
                      :disabled="regeneratingId === row.id"
                    >
                      {{ regeneratingId === row.id ? '正在生成...' : '重新生成铭牌 PDF' }}
                    </el-dropdown-item>
                    <el-dropdown-item command="delete" divided>删除</el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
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
import { computed, onMounted, ref } from 'vue'
import FilterCard from '../../../components/FilterCard.vue'
import { useRouter } from 'vue-router'
import {
  ArrowDown, Box, Edit, MoreFilled, Plus, Refresh, Search,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../../api/request'
import { useSystemSettingStore } from '../../../stores/systemSetting'
import { requirePerm } from '../../../utils/perm'
import { NAMEPLATE_DOC_ACTIONS, generateNameplateDoc } from './nameplateDocs'

const router = useRouter()
const settingStore = useSystemSettingStore()
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const search = ref('')
const regeneratingId = ref(null)
const packingId = ref(null)

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (search.value.trim()) params.q = search.value.trim()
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

const resetSearch = () => {
  search.value = ''
  onSearch()
}

const openAdd = () => {
  if (!requirePerm(['projectnameplate_add'], '新增项目铭牌')) return
  router.push('/shipping-docs/new')
}

const openEdit = (row) => {
  if (!requirePerm(['projectnameplate_edit'], '编辑项目铭牌')) return
  router.push(`/shipping-docs/edit/${row.id}`)
}

const handleRegenerate = async (row) => {
  if (!requirePerm(['projectnameplate_edit'], '重新生成项目铭牌')) return
  regeneratingId.value = row.id
  try {
    const data = await request.post(`/project-nameplate/${row.id}/generate-pdf/`)
    const pdf = data.pdf
    if (pdf?.generated) {
      ElMessage.success(`重新生成成功，铭牌 PDF 已更新（${pdf.pages || 1} 页）`)
    } else if (pdf?.error) {
      ElMessage.warning(`重新生成失败：${pdf.error}`)
    } else {
      ElMessage.success('重新生成成功')
    }
  } finally {
    regeneratingId.value = null
  }
}

const handlePacking = async (row, kind) => {
  if (!requirePerm(['projectnameplate_edit'], '生成资料')) return
  packingId.value = row.id
  try {
    await generateNameplateDoc(row.id, kind)
  } finally {
    packingId.value = null
  }
}

const handleMore = (row, command) => {
  if (command === 'regenerate') return handleRegenerate(row)
  if (command === 'delete') return handleDelete(row)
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
.shipping-page { display: flex; flex-direction: column; gap: 12px; }
.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}
.page-head h2 {
  margin: 0;
  color: var(--text-main);
  font-size: 20px;
  font-weight: 700;
}
.page-sub {
  margin: 5px 0 0;
  color: #909399;
  font-size: 13px;
}
.page-actions { display: flex; gap: 8px; flex-shrink: 0; }
.filter-card :deep(.el-card__body) { padding: 14px 16px; }
.filter-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.spacer { flex: 1; }
.record-count { color: #909399; font-size: 13px; }
.table-card :deep(.el-card__body) { padding: 0 16px 14px; }
.project-cell { display: flex; flex-direction: column; gap: 4px; }
.project-line { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.project-number {
  color: #303133;
  font-size: 14px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.project-product { color: #606266; font-size: 13px; }
.param-tags { display: flex; flex-direction: column; align-items: flex-start; gap: 4px; }
.action-row { display: flex; align-items: center; justify-content: center; gap: 6px; }
.op-more { padding: 5px; }
.dropdown-arrow { margin-left: 2px; }
.pagination-row { display: flex; justify-content: flex-end; padding-top: 14px; }
.muted { color: #c0c4cc; }
@media (max-width: 900px) {
  .page-head { flex-direction: column; }
  .filter-row :deep(.el-input) { width: 100% !important; }
}
</style>
