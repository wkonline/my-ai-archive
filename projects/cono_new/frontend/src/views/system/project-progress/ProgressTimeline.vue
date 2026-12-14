<template>
  <div class="timeline-card" v-loading="loading">
    <div class="legend">
      <span v-for="item in legend" :key="item.key" class="legend-item">
        <i :style="{ background: item.color }" />{{ item.label }}
      </span>
      <span class="legend-today"><i />今天</span>
    </div>

    <el-empty v-if="!rows.length" description="暂无项目" />
    <div v-else-if="!range" class="no-range">暂无排期数据</div>
    <div v-else class="timeline-scroll">
      <div class="timeline-header">
        <div class="project-col">项目</div>
        <div class="track-header">
          <div
            v-for="month in months"
            :key="month.key"
            class="month-cell"
            :style="{ left: month.left + '%', width: month.width + '%' }"
          >
            {{ month.label }}
          </div>
        </div>
      </div>

      <div
        v-for="row in rows"
        :key="row.id"
        class="timeline-row"
        @click="$emit('select', row)"
      >
        <div class="project-col project-cell">
          <div class="project-line">
            <span class="plan-number">{{ row.plan_number }}</span>
            <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
              未关联合同
            </el-tag>
          </div>
          <div class="customer">{{ row.customer_name || '未关联客户' }}</div>
          <div class="product">{{ row.productcategory_name }} / {{ row.product_model }}</div>
        </div>
        <div class="track">
          <div
            v-for="month in months"
            :key="month.key"
            class="month-line"
            :style="{ left: month.left + '%' }"
          />
          <div class="bar" :style="barStyle(row)" />
          <span
            v-for="milestone in milestones(row)"
            :key="milestone.key"
            class="milestone-dot"
            :style="{ left: milestone.left + '%', background: milestone.color }"
            :title="`${milestone.label} ${milestone.date}`"
          />
          <div
            v-if="todayLeft !== null"
            class="today-line"
            :style="{ left: todayLeft + '%' }"
            title="今天"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
defineEmits(['select'])

const DAY = 24 * 60 * 60 * 1000
const legend = [
  { key: 'plan', label: '计划', color: '#909399' },
  { key: 'electrical', label: '电气', color: '#409eff' },
  { key: 'mechanical', label: '机构', color: '#36cfc9' },
  { key: 'task', label: '派单', color: '#e6a23c' },
  { key: 'delivery', label: '发货', color: '#67c23a' },
]

const parseDate = (value) => {
  if (!value) return null
  const text = String(value)
  const normalized = /^\d{4}-\d{2}-\d{2}$/.test(text) ? `${text}T00:00:00` : text
  const date = new Date(normalized)
  return Number.isNaN(date.getTime()) ? null : date
}

const dateValue = (value) => parseDate(value)?.getTime() ?? null

const range = computed(() => {
  const values = []
  for (const row of props.rows) {
    values.push(dateValue(row.effective_date), dateValue(row.delivery_date))
    for (const value of Object.values(row.milestones || {})) {
      values.push(dateValue(value))
    }
  }
  if (!values.length) return null
  const valid = values.filter(value => value !== null)
  if (!valid.length) return null
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  let start = Math.min(...valid, today.getTime())
  let end = Math.max(...valid, today.getTime())
  const padding = Math.max(7 * DAY, (end - start) * 0.04)
  start -= padding
  end += padding
  if (end - start < 30 * DAY) end = start + 30 * DAY
  return { start, end, span: end - start }
})

const leftOf = (value) => {
  const time = dateValue(value)
  if (time === null || !range.value) return null
  return Math.min(100, Math.max(0, ((time - range.value.start) / range.value.span) * 100))
}

const months = computed(() => {
  if (!range.value) return []
  const startDate = new Date(range.value.start)
  const endDate = new Date(range.value.end)
  const cursor = new Date(startDate.getFullYear(), startDate.getMonth(), 1)
  const result = []
  while (cursor.getTime() <= endDate.getTime()) {
    const monthStart = Math.max(cursor.getTime(), range.value.start)
    const next = new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1)
    const monthEnd = Math.min(next.getTime(), range.value.end)
    result.push({
      key: `${cursor.getFullYear()}-${cursor.getMonth()}`,
      label: cursor.getMonth() === 0
        ? `${cursor.getFullYear()}年1月`
        : `${cursor.getMonth() + 1}月`,
      left: ((monthStart - range.value.start) / range.value.span) * 100,
      width: ((monthEnd - monthStart) / range.value.span) * 100,
    })
    cursor.setMonth(cursor.getMonth() + 1)
  }
  return result
})

const todayLeft = computed(() => {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  if (!range.value || today.getTime() < range.value.start || today.getTime() > range.value.end) {
    return null
  }
  return ((today.getTime() - range.value.start) / range.value.span) * 100
})

const barColor = (row) => {
  if (row.is_overdue) return '#f56c6c'
  return {
    pending: '#c0c4cc',
    electrical: '#409eff',
    mechanical: '#36cfc9',
    producing: '#e6a23c',
    completed: '#67c23a',
  }[row.progress_status] || '#409eff'
}

const barStyle = (row) => {
  const start = dateValue(row.effective_date) ?? dateValue(row.milestones?.plan_created)
  const end = dateValue(row.delivery_date)
    ?? dateValue(row.milestones?.delivery_created)
    ?? dateValue(row.milestones?.task_created)
    ?? start
  if (start === null || end === null || !range.value) return { display: 'none' }
  const left = Math.min(100, Math.max(0, ((start - range.value.start) / range.value.span) * 100))
  const right = Math.min(100, Math.max(0, ((end - range.value.start) / range.value.span) * 100))
  return {
    left: `${left}%`,
    width: `${Math.max(right - left, 0.6)}%`,
    background: barColor(row),
  }
}

const milestones = (row) => {
  const config = [
    { key: 'plan_created', label: '计划', color: '#909399', value: row.milestones?.plan_created },
    { key: 'electrical_uploaded', label: '电气', color: '#409eff', value: row.milestones?.electrical_uploaded },
    { key: 'mechanical_uploaded', label: '机构', color: '#36cfc9', value: row.milestones?.mechanical_uploaded },
    { key: 'task_created', label: '派单', color: '#e6a23c', value: row.milestones?.task_created },
    { key: 'delivery_created', label: '发货', color: '#67c23a', value: row.milestones?.delivery_created },
  ]
  return config
    .map(item => ({ ...item, left: leftOf(item.value), date: formatDate(item.value) }))
    .filter(item => item.left !== null)
}

const formatDate = (value) => (value ? String(value).slice(0, 10) : '')
</script>

<style scoped>
.timeline-card {
  padding: 12px 14px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
}
.legend {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 10px;
  color: #909399;
  font-size: 12px;
}
.legend-item, .legend-today {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.legend-item i, .legend-today i {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #dcdfe6;
}
.legend-today { margin-left: auto; color: #f56c6c; }
.legend-today i { width: 2px; height: 12px; border-radius: 0; background: #f56c6c; }
.timeline-scroll { overflow-x: auto; }
.timeline-header, .timeline-row {
  display: flex;
  min-width: 980px;
}
.timeline-header {
  height: 34px;
  border-bottom: 1px solid #ebeef5;
}
.project-col {
  flex: 0 0 250px;
  width: 250px;
  padding: 0 10px;
}
.track-header, .track {
  position: relative;
  flex: 1;
  min-width: 0;
}
.month-cell {
  position: absolute;
  top: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  padding-left: 6px;
  border-left: 1px solid #ebeef5;
  color: #909399;
  font-size: 11px;
  white-space: nowrap;
}
.timeline-row {
  min-height: 62px;
  border-bottom: 1px solid #f2f6fc;
  cursor: pointer;
  transition: background 0.15s;
}
.timeline-row:hover { background: #f5f7fa; }
.project-cell {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 3px;
  padding-top: 7px;
  padding-bottom: 7px;
}
.project-line {
  display: flex;
  align-items: center;
  gap: 6px;
}
.plan-number {
  overflow: hidden;
  color: #303133;
  font-size: 12px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.customer, .product {
  overflow: hidden;
  color: #909399;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.product { color: #606266; }
.track {
  min-height: 62px;
}
.month-line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 1px;
  background: #f2f6fc;
}
.bar {
  position: absolute;
  top: 26px;
  height: 8px;
  border-radius: 5px;
  opacity: 0.75;
}
.milestone-dot {
  position: absolute;
  top: 24px;
  width: 11px;
  height: 11px;
  margin-left: -5px;
  border: 2px solid #fff;
  border-radius: 50%;
  box-shadow: 0 0 0 1px rgb(0 0 0 / 8%);
  cursor: help;
}
.today-line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 1px;
  background: #f56c6c;
  opacity: 0.8;
}
.today-line::before {
  position: absolute;
  top: 0;
  left: -3px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #f56c6c;
  content: '';
}
.no-range {
  padding: 40px 0;
  color: #909399;
  font-size: 13px;
  text-align: center;
}
</style>
