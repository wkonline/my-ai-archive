<template>
  <el-card shadow="never" class="table-card">
    <el-table
      :data="rows"
      v-loading="loading"
      row-key="id"
      stripe
      border
      @row-click="row => $emit('select', row)"
    >
      <el-table-column label="序号" width="60" align="center">
        <template #default="{ $index }">{{ startIndex + $index + 1 }}</template>
      </el-table-column>
      <el-table-column label="项目编号" min-width="180">
        <template #default="{ row }">
          <div class="plan-cell">
            <span>{{ row.plan_number }}</span>
            <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
              未关联合同
            </el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="客户ID" min-width="150" show-overflow-tooltip>
        <template #default="{ row }">{{ customerLabel(row) }}</template>
      </el-table-column>
      <el-table-column label="产品" min-width="160" show-overflow-tooltip>
        <template #default="{ row }">
          {{ row.productcategory_name }} / {{ row.product_model }}
        </template>
      </el-table-column>
      <el-table-column prop="quantity" label="数量" width="70" align="center" />
      <el-table-column prop="effective_date" label="生效日期" width="105" align="center" />
      <el-table-column prop="delivery_date" label="交货日期" width="105" align="center" />
      <el-table-column label="当前进度" width="135" align="center">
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
      <el-table-column label="图纸" width="150" align="center">
        <template #default="{ row }">
          <el-tag :type="row.has_electrical ? 'success' : 'info'" size="small" effect="plain">
            电气{{ row.has_electrical ? '✓' : '×' }}
          </el-tag>
          <el-tag :type="row.has_mechanical ? 'success' : 'info'" size="small" effect="plain">
            机构{{ row.has_mechanical ? '✓' : '×' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="缺资料" width="115">
        <template #default="{ row }">
          <span v-if="row.missing_items?.length" class="missing">
            {{ row.missing_items.join('、') }}
          </span>
          <span v-else class="muted">—</span>
        </template>
      </el-table-column>
      <el-table-column label="交期状态" width="115" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.is_overdue" type="danger" size="small">
            逾期 {{ Math.abs(row.days_to_delivery) }} 天
          </el-tag>
          <el-tag v-else-if="row.progress_status !== 'completed' && row.days_to_delivery !== null && row.days_to_delivery <= 7" type="warning" size="small">
            {{ row.days_to_delivery === 0 ? '今天到期' : `还剩 ${row.days_to_delivery} 天` }}
          </el-tag>
          <span v-else class="muted">{{ row.progress_status === 'completed' ? '已完成' : '正常' }}</span>
        </template>
      </el-table-column>
    </el-table>
  </el-card>
</template>

<script setup>
import { customerLabel } from './customer'

defineProps({
  rows: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  startIndex: { type: Number, default: 0 },
})
defineEmits(['select'])

const statusType = (status) => ({
  pending: 'info',
  electrical: 'primary',
  mechanical: 'warning',
  producing: 'warning',
  completed: 'success',
}[status] || 'info')
</script>

<style scoped>
.table-card :deep(.el-table__row) { cursor: pointer; }
.plan-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}
.missing { color: #f56c6c; }
.muted { color: #c0c4cc; }
</style>
