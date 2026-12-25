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
            <span class="plan-number">{{ row.project_number }}</span>
            <div class="card-tags">
              <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
                未关联合同
              </el-tag>
              <el-tag v-if="row.missing_items?.length" size="small" type="danger" effect="plain">
                缺资料
              </el-tag>
            </div>
          </div>
          <div class="customer">{{ customerLabel(row) }}</div>
          <div class="product">
            <span>{{ productLabel(row) }}</span>
          </div>
          <div class="meta">
            <span>{{ row.product_count }} 个产品</span>
            <span>交期 {{ row.delivery_date || '未定' }}</span>
          </div>
          <div v-if="phaseHint(row)" class="phase-hint">{{ phaseHint(row) }}</div>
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
              缺 {{ row.missing_items.slice(0, 2).join('、') }}{{ row.missing_items.length > 2 ? '…' : '' }}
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
  { key: 'plan', label: '生产计划', color: '#909399' },
  { key: 'preparation', label: '项目筹备', color: '#409eff' },
  { key: 'purchase', label: '待采购', color: '#b88230' },
  { key: 'production', label: '生产中', color: '#e6a23c' },
  { key: 'shipping', label: '入库待发', color: '#67c23a' },
  { key: 'completed', label: '已完成', color: '#67c23a' },
]

const grouped = computed(() => {
  const result = Object.fromEntries(columns.map(column => [column.key, []]))
  for (const row of props.rows) {
    const status = row.progress_status === 'packaging' ? 'shipping' : row.progress_status
    const target = result[status] || result.plan
    target.push(row)
  }
  return result
})

const productLabel = (row) => {
  const first = row.products?.[0]
  if (!first) return '暂无产品'
  const name = [first.productcategory_name, first.product_model].filter(Boolean).join(' / ')
  return row.product_count > 1 ? `${name} 等 ${row.product_count} 个产品` : name
}

const progressColor = (row) => ({
  plan: '#909399',
  preparation: '#409eff',
  purchase: '#b88230',
  production: '#e6a23c',
  packaging: '#36cfc9',
  shipping: '#67c23a',
  completed: '#67c23a',
}[row.progress_status] || '#409eff')

const phaseHint = (row) => {
  if (row.progress_status === 'packaging') {
    return row.milestones?.packaged ? `入库 ${row.milestones.packaged}` : '已包装入库'
  }
  if (row.progress_status === 'shipping') {
    const missing = row.missing_items || []
    const packingMissing = missing.some(item => item.includes('装箱清单'))
    if (!packingMissing && missing.includes('客户发货')) return '装箱清单已齐，待登记发货'
  }
  return ''
}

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
  grid-template-columns: repeat(6, minmax(210px, 1fr));
  gap: 12px;
  align-items: start;
  overflow-x: auto;
  padding-bottom: 4px;
}
.board-column {
  min-width: 210px;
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
  margin-top: 5px;
  overflow: hidden;
  color: #303133;
  font-size: 12px;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.meta {
  display: flex;
  justify-content: space-between;
  gap: 6px;
  margin-top: 7px;
  color: #909399;
  font-size: 11px;
}
.phase-hint {
  margin-top: 6px;
  color: #409eff;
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
  .board { grid-template-columns: repeat(6, 210px); }
}
</style>
