<template>
  <div class="board" v-loading="loading">
    <div v-for="column in columns" :key="column.key" class="board-column">
      <div class="column-head" :style="{ borderTopColor: column.color }">
        <span class="column-dot" :style="{ background: column.color }" />
        <span class="column-title">{{ column.label }}</span>
        <span class="column-count">{{ grouped[column.key].length }}</span>
      </div>
      <div class="column-body">
        <div
          v-for="row in grouped[column.key]"
          :key="row.id"
          class="project-card"
          :class="{ overdue: row.is_overdue, completed: row.progress_status === 'completed' }"
          @click="$emit('select', row)"
        >
          <div class="card-top">
            <span class="plan-number">{{ row.plan_number }}</span>
            <div class="card-tags">
              <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
                未关联合同
              </el-tag>
              <el-tag v-if="row.missing_drawings?.length" size="small" type="danger" effect="plain">
                缺图纸
              </el-tag>
            </div>
          </div>
          <div class="customer">{{ customerLabel(row) }}</div>
          <div class="product">
            <span>{{ row.productcategory_name }}</span>
            <span class="model">{{ row.product_model }}</span>
          </div>
          <div class="meta">
            <span>{{ row.quantity }} {{ row.unit_display }}</span>
            <span>交期 {{ row.delivery_date || '未定' }}</span>
          </div>
          <div class="progress-line">
            <el-progress
              :percentage="row.progress_percent"
              :show-text="false"
              :stroke-width="7"
              :color="progressColor(row)"
            />
            <span class="percent">{{ row.progress_percent }}%</span>
          </div>
          <div class="card-foot">
            <span v-if="deliveryHint(row)" class="delivery-hint" :class="{ danger: row.is_overdue }">
              {{ deliveryHint(row) }}
            </span>
            <span v-if="row.missing_items?.length" class="missing">
              缺 {{ row.missing_items.join('、') }}
            </span>
          </div>
        </div>
        <el-empty v-if="!grouped[column.key].length" :image-size="42" description="暂无项目" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { customerLabel } from './customer'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
defineEmits(['select'])

const columns = [
  { key: 'pending', label: '待排产', color: '#909399' },
  { key: 'electrical', label: '电气图纸', color: '#409eff' },
  { key: 'mechanical', label: '机构图纸', color: '#36cfc9' },
  { key: 'producing', label: '生产中', color: '#e6a23c' },
  { key: 'completed', label: '已完成', color: '#67c23a' },
]

const grouped = computed(() => {
  const result = Object.fromEntries(columns.map(column => [column.key, []]))
  for (const row of props.rows) {
    const target = result[row.progress_status] || result.pending
    target.push(row)
  }
  for (const rows of Object.values(result)) {
    rows.sort((a, b) => {
      if (a.is_overdue !== b.is_overdue) return a.is_overdue ? -1 : 1
      return (a.days_to_delivery ?? 99999) - (b.days_to_delivery ?? 99999)
    })
  }
  return result
})

const progressColor = (row) => ({
  pending: '#909399',
  electrical: '#409eff',
  mechanical: '#36cfc9',
  producing: '#e6a23c',
  completed: '#67c23a',
}[row.progress_status] || '#409eff')

const deliveryHint = (row) => {
  if (row.progress_status === 'completed') return ''
  if (row.is_overdue) return `逾期 ${Math.abs(row.days_to_delivery)} 天`
  if (row.days_to_delivery === null || row.days_to_delivery === undefined) return ''
  if (row.days_to_delivery === 0) return '今天到期'
  if (row.days_to_delivery <= 7) return `还剩 ${row.days_to_delivery} 天`
  return ''
}
</script>

<style scoped>
.board {
  display: grid;
  grid-template-columns: repeat(5, minmax(230px, 1fr));
  gap: 12px;
  align-items: start;
  overflow-x: auto;
  padding-bottom: 4px;
}
.board-column {
  min-width: 230px;
  background: #f5f7fa;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  min-height: 260px;
}
.column-head {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 11px 12px;
  border-top: 3px solid;
  border-radius: 8px 8px 0 0;
  background: #fff;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
}
.column-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}
.column-title { flex: 1; }
.column-count {
  min-width: 20px;
  padding: 1px 6px;
  border-radius: 10px;
  background: #ecf5ff;
  color: #409eff;
  font-size: 12px;
  text-align: center;
}
.column-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 8px;
  max-height: 640px;
  overflow-y: auto;
}
.project-card {
  padding: 10px;
  border: 1px solid #e4e7ed;
  border-left: 3px solid #dcdfe6;
  border-radius: 7px;
  background: #fff;
  cursor: pointer;
  transition: box-shadow 0.15s, transform 0.15s;
}
.project-card:hover {
  box-shadow: 0 4px 14px rgb(0 0 0 / 10%);
  transform: translateY(-1px);
}
.project-card.overdue { border-left-color: #f56c6c; }
.project-card.completed { border-left-color: #67c23a; opacity: 0.86; }
.card-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.card-tags {
  display: flex;
  flex-shrink: 0;
  gap: 4px;
}
.plan-number {
  overflow: hidden;
  color: #303133;
  font-size: 13px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.customer {
  margin-top: 5px;
  overflow: hidden;
  color: #606266;
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.product {
  display: flex;
  gap: 6px;
  margin-top: 5px;
  overflow: hidden;
  color: #303133;
  font-size: 12px;
  white-space: nowrap;
}
.model { color: #909399; }
.meta {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  margin-top: 7px;
  color: #909399;
  font-size: 11px;
}
.progress-line {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}
.progress-line :deep(.el-progress) { flex: 1; }
.percent {
  width: 34px;
  color: #606266;
  font-size: 11px;
  text-align: right;
}
.card-foot {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  margin-top: 6px;
  min-height: 16px;
  font-size: 11px;
}
.delivery-hint { color: #e6a23c; }
.delivery-hint.danger { color: #f56c6c; font-weight: 600; }
.missing {
  flex: 1;
  color: #f56c6c;
  line-height: 1.4;
  text-align: right;
  white-space: normal;
}
@media (max-width: 1200px) {
  .board { grid-template-columns: repeat(5, 220px); }
}
</style>
