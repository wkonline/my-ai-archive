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
              <span class="plan-number">{{ row.plan_number }}</span>
              <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
                未关联合同
              </el-tag>
            </div>
            <div class="product-line">
              <span class="product-name">{{ row.productcategory_name }}</span>
              <span class="model">{{ row.product_model }}</span>
            </div>
            <div class="product-meta">
              <span>{{ row.quantity }} {{ row.unit_display }}</span>
              <template v-if="row.production_man_name">
                <span class="meta-divider">·</span>
                <span>负责人 {{ row.production_man_name }}</span>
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

      <el-table-column label="进度" min-width="215">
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
              <span v-if="row.progress_status === 'completed'" class="done-text">已完成</span>
            </div>
          </div>
        </template>
      </el-table-column>

      <el-table-column label="资料" min-width="200">
        <template #default="{ row }">
          <div class="doc-tags">
            <el-tag :type="row.has_electrical ? 'success' : 'info'" size="small" effect="plain">
              电气{{ row.has_electrical ? '✓' : '×' }}
            </el-tag>
            <el-tag :type="row.has_mechanical ? 'success' : 'info'" size="small" effect="plain">
              机械{{ row.has_mechanical ? '✓' : '×' }}
            </el-tag>
          </div>
          <div v-if="row.missing_items?.length" class="missing">
            缺 {{ row.missing_items.join('、') }}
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

const progressColor = (row) => ({
  pending: '#909399',
  electrical: '#409eff',
  mechanical: '#36cfc9',
  producing: '#e6a23c',
  completed: '#67c23a',
}[row.progress_status] || '#409eff')

const preparationDone = (row) => [
  row.milestones?.bom_confirmed,
  row.has_electrical,
  row.has_mechanical,
].filter(Boolean).length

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
.model { color: #909399; }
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
.done-text { color: #67c23a; }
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
