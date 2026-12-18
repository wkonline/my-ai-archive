<template>
  <el-card shadow="never" class="table-card">
    <el-table
      :data="rows"
      v-loading="loading"
      row-key="id"
      stripe
      border
      :row-class-name="rowClassName"
      @row-click="row => $emit('select', row)"
    >
      <el-table-column label="序号" width="58" align="center">
        <template #default="{ $index }">{{ startIndex + $index + 1 }}</template>
      </el-table-column>

      <el-table-column label="项目 / 产品" min-width="280">
        <template #default="{ row }">
          <div class="project-cell">
            <div class="project-head">
              <span class="plan-number">{{ row.project_number }}</span>
              <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
                未关联合同
              </el-tag>
            </div>
            <div class="product-line">
              <span class="product-name">{{ customerLabel(row) }}</span>
            </div>
            <div class="product-meta">
              <span>{{ row.product_count }} 个产品</span>
              <template v-if="row.products?.[0]">
                <span class="meta-divider">·</span>
                <span>{{ row.products[0].productcategory_name }} / {{ row.products[0].product_model }}</span>
              </template>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="日期" width="132">
        <template #default="{ row }">
          <div class="date-line">
            <span class="date-label">生效</span>{{ row.effective_date || '—' }}
          </div>
          <div class="date-line">
            <span class="date-label">交期</span>{{ row.delivery_date || '—' }}
          </div>
        </template>
      </el-table-column>

      <el-table-column label="当前阶段" min-width="210">
        <template #default="{ row }">
          <div class="progress-cell">
            <div class="progress-head">
              <el-tag :type="statusType(row.progress_status)" size="small" effect="plain">
                {{ row.progress_status_display }}
              </el-tag>
              <span class="progress-percent">{{ row.progress_percent }}%</span>
            </div>
            <el-progress
              :percentage="row.progress_percent"
              :show-text="false"
              :stroke-width="6"
              :color="progressColor(row)"
            />
            <div class="prep-line">
              <span>筹备 {{ preparationDone(row) }}/3</span>
              <span>产品 {{ productDone(row) }}/{{ row.product_count }}</span>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="阶段资料" min-width="230">
        <template #default="{ row }">
          <div class="doc-tags">
            <el-tag :type="stageDone(row, 'electrical') ? 'success' : 'info'" size="small" effect="plain">
              电气{{ stageDone(row, 'electrical') ? '✓' : '×' }}
            </el-tag>
            <el-tag :type="stageDone(row, 'mechanical') ? 'success' : 'info'" size="small" effect="plain">
              机械{{ stageDone(row, 'mechanical') ? '✓' : '×' }}
            </el-tag>
            <el-tag type="success" size="small" effect="plain">BOM 自动</el-tag>
            <el-tag :type="stageDone(row, 'power_packing') ? 'success' : 'info'" size="small" effect="plain">
              电源装箱{{ stageDone(row, 'power_packing') ? '✓' : '×' }}
            </el-tag>
            <el-tag v-if="row.accessory_required" :type="stageDone(row, 'accessory_packing') ? 'success' : 'info'" size="small" effect="plain">
              附件装箱{{ stageDone(row, 'accessory_packing') ? '✓' : '×' }}
            </el-tag>
          </div>
          <div v-if="row.missing_items?.length" class="missing">
            缺 {{ row.missing_items.slice(0, 3).join('、') }}{{ row.missing_items.length > 3 ? '…' : '' }}
          </div>
          <div v-else class="doc-ok">资料齐全</div>
        </template>
      </el-table-column>

      <el-table-column label="交期状态" width="118" align="center">
        <template #default="{ row }">
          <el-tag v-if="row.is_overdue" type="danger" size="small">
            逾期 {{ Math.abs(row.days_to_delivery) }} 天
          </el-tag>
          <el-tag
            v-else-if="row.progress_status !== 'completed' && row.days_to_delivery !== null && row.days_to_delivery <= 7"
            type="warning"
            size="small"
          >
            {{ row.days_to_delivery === 0 ? '今天到期' : `还剩 ${row.days_to_delivery} 天` }}
          </el-tag>
          <span v-else class="muted">{{ row.progress_status === 'completed' ? '已完成' : '正常' }}</span>
        </template>
      </el-table-column>

      <el-table-column label="" width="62" align="center">
        <template #default>
          <span class="detail-link">查看</span>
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
  plan: 'info',
  preparation: 'primary',
  purchase: 'warning',
  production: 'warning',
  packaging: 'warning',
  shipping: 'success',
  completed: 'success',
}[status] || 'info')

const progressColor = (row) => ({
  plan: '#909399',
  preparation: '#409eff',
  purchase: '#b88230',
  production: '#e6a23c',
  packaging: '#36cfc9',
  shipping: '#67c23a',
  completed: '#67c23a',
}[row.progress_status] || '#409eff')

const stageDone = (row, code) => Boolean(
  row.stages?.find(stage => stage.code === code)?.done,
)

const preparationDone = (row) => ['bom', 'electrical', 'mechanical']
  .filter(code => stageDone(row, code)).length

const productDone = (row) => (row.products || []).filter(product => {
  const main = product.stages?.find(stage => stage.code === 'main_task')?.done
  const nameplate = product.stages?.find(stage => stage.code === 'nameplate')?.done
  return main && nameplate
}).length

const rowClassName = ({ row }) => {
  if (row.is_overdue) return 'row-overdue'
  if (row.progress_status === 'completed') return 'row-completed'
  return ''
}
</script>

<style scoped>
.table-card :deep(.el-table__row) { cursor: pointer; }
.table-card :deep(.el-table__row.row-overdue > td:first-child) {
  box-shadow: inset 3px 0 #f56c6c;
}
.table-card :deep(.el-table__row.row-completed > td:first-child) {
  box-shadow: inset 3px 0 #67c23a;
}
.project-cell { min-width: 0; }
.project-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.plan-number {
  color: #303133;
  font-size: 13px;
  font-weight: 700;
}
.product-line {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 5px;
  margin-top: 4px;
  color: #606266;
  font-size: 12px;
}
.product-name { font-weight: 500; }
.product-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 3px;
  color: #a8abb2;
  font-size: 11px;
}
.meta-divider { color: #dcdfe6; }
.date-line {
  color: #606266;
  font-size: 12px;
  line-height: 20px;
}
.date-label {
  display: inline-block;
  width: 30px;
  color: #a8abb2;
  font-size: 11px;
}
.progress-cell { min-width: 0; }
.progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 5px;
}
.progress-percent {
  color: #606266;
  font-size: 12px;
  font-weight: 600;
}
.prep-line {
  display: flex;
  justify-content: space-between;
  margin-top: 4px;
  color: #a8abb2;
  font-size: 10.5px;
}
.doc-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.missing {
  margin-top: 5px;
  color: #f56c6c;
  font-size: 11px;
  line-height: 1.35;
}
.doc-ok {
  margin-top: 5px;
  color: #67c23a;
  font-size: 11px;
}
.muted { color: #c0c4cc; }
.detail-link {
  color: #1f5fbf;
  font-size: 12px;
}
.detail-link:hover { text-decoration: underline; }
</style>
