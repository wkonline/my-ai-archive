<template>
  <div>
    <div class="page-head">
      <h2>项目进度表</h2>
      <div class="page-actions">
        <el-button @click="fetchList">
          <el-icon><Refresh /></el-icon>&nbsp;刷新
        </el-button>
      </div>
    </div>

    <el-card shadow="never" class="filter-card">
      <template #header>
        <div class="filter-head">
          <span class="filter-title"><el-icon><Search /></el-icon> 检索条件</span>
          <el-link type="primary" :underline="false" @click="resetFilter">
            <el-icon><Refresh /></el-icon>&nbsp;清空条件
          </el-link>
        </div>
      </template>
      <div class="filter-body">
        <el-form inline @submit.prevent="onSearch">
          <el-form-item label="开始日期">
            <el-date-picker v-model="startDate" type="date" value-format="YYYY-MM-DD" placeholder="开始日期" style="width:160px" />
          </el-form-item>
          <el-form-item label="结束日期">
            <el-date-picker v-model="endDate" type="date" value-format="YYYY-MM-DD" placeholder="结束日期" style="width:160px" />
          </el-form-item>
          <el-form-item label="快速检索">
            <el-input v-model="keyword" placeholder="项目编号、客户、产品名称或型号" clearable style="width:300px" @keyup.enter="onSearch" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon>&nbsp;查询</el-button>
          </el-form-item>
        </el-form>
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <div class="progress-head">
          <span class="card-title"><el-icon><TrendCharts /></el-icon> 项目进度</span>
          <span class="progress-tip">生产计划保存后自动进入待排产，图纸和单据状态自动检测</span>
        </div>
      </template>

      <el-table :data="list" stripe border v-loading="loading" row-key="id">
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="plan_number" label="项目编号" min-width="160" fixed show-overflow-tooltip />
        <el-table-column prop="customer_name" label="客户名称" min-width="180" show-overflow-tooltip />
        <el-table-column prop="productcategory_name" label="产品名称" min-width="140" show-overflow-tooltip />
        <el-table-column prop="product_model" label="产品型号" min-width="130" show-overflow-tooltip />
        <el-table-column prop="quantity" label="数量" width="70" align="center" />
        <el-table-column prop="effective_date" label="生效日期" width="105" align="center" />
        <el-table-column prop="delivery_date" label="交货日期" width="105" align="center" />
        <el-table-column label="当前进度" width="145" align="center">
          <template #default="{ row }">
            <el-tag :type="statusType(row.progress_status)" effect="dark">
              {{ row.progress_status_display }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="完成度" width="145">
          <template #default="{ row }">
            <el-progress
              :percentage="row.progress_percent"
              :status="row.progress_status === 'completed' ? 'success' : ''"
              :stroke-width="8"
            />
          </template>
        </el-table-column>
        <el-table-column label="待排产" width="80" align="center">
          <template #default>
            <el-icon class="step-done"><CircleCheck /></el-icon>
          </template>
        </el-table-column>
        <el-table-column label="电气图纸" width="95" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.has_electrical" type="success" effect="plain">已上传</el-tag>
            <el-tag v-else type="info" effect="plain">未上传</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="装箱资料" width="95" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.has_packing" type="success" effect="plain">已上传</el-tag>
            <el-tag v-else type="info" effect="plain">未上传</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="机构图纸" width="95" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.has_mechanical" type="success" effect="plain">已上传</el-tag>
            <el-tag v-else type="info" effect="plain">未上传</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="生产中" width="95" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.has_task" type="success" effect="plain">已提交</el-tag>
            <el-tag v-else type="info" effect="plain">未提交</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="已完成" width="95" align="center">
          <template #default="{ row }">
            <el-tag v-if="row.has_delivery" type="success" effect="plain">已提交</el-tag>
            <el-tag v-else type="info" effect="plain">未提交</el-tag>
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
import { ref, computed, onMounted } from 'vue'
import { Search, Refresh, TrendCharts, CircleCheck } from '@element-plus/icons-vue'
import request from '../../api/request'
import { useSystemSettingStore } from '../../stores/systemSetting'

const settingStore = useSystemSettingStore()
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const startDate = ref('')
const endDate = ref('')
const keyword = ref('')

const statusType = (status) => ({
  pending: 'info',
  electrical: 'warning',
  mechanical: 'warning',
  producing: 'primary',
  completed: 'success',
}[status] || 'info')

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (startDate.value) params.start_date = startDate.value
    if (endDate.value) params.end_date = endDate.value
    if (keyword.value.trim()) params.keyword = keyword.value.trim()
    const data = await request.get('/project-progress/', { params })
    const results = data.results || data
    list.value = results.map((item, index) => ({
      ...item,
      order_number: (page.value - 1) * page_size.value + index + 1,
    }))
    total.value = data.count ?? list.value.length
  } finally {
    loading.value = false
  }
}

const onSearch = () => {
  page.value = 1
  fetchList()
}

const resetFilter = () => {
  startDate.value = ''
  endDate.value = ''
  keyword.value = ''
  page.value = 1
  fetchList()
}

onMounted(fetchList)
</script>

<style scoped>
.progress-head {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.progress-tip {
  color: #909399;
  font-size: 12px;
}
.step-done {
  color: #67c23a;
  font-size: 18px;
  vertical-align: middle;
}
</style>
