<template>
  <div class="timeline-card" v-loading="loading">
    <el-empty v-if="!rows.length" description="暂无项目" />
    <div v-else class="timeline-list">
      <article
        v-for="row in rows"
        :key="row.id"
        class="progress-card"
        :style="{ '--accent': accent(row) }"
        @click="$emit('select', row)"
      >
        <header class="card-head">
          <div class="head-main">
            <span class="plan-number">{{ row.plan_number }}</span>
            <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
              未关联合同
            </el-tag>
            <span class="status-tag">{{ row.progress_status_display }}</span>
          </div>
          <div class="head-meta">
            <span>{{ customerLabel(row) }}</span>
            <span class="meta-sep">·</span>
            <span>{{ row.productcategory_name }} / {{ row.product_model }}</span>
          </div>
        </header>

        <div class="stepper">
          <div class="stepper-line">
            <span class="stepper-fill" :style="{ width: fillWidth(row) }" />
          </div>
          <div
            v-for="(step, index) in steps(row)"
            :key="step.key"
            class="step"
            :class="{
              done: index < activeIndex(row),
              current: index === activeIndex(row),
              future: index > activeIndex(row),
            }"
          >
            <span class="step-label">{{ step.label }}</span>
            <span
              class="step-dot"
              role="button"
              tabindex="0"
              :title="`${step.label}${step.date ? '：' + step.date : '：待完成'}，点击查看详情`"
              @click.stop="$emit('select', row)"
              @keyup.enter.stop="$emit('select', row)"
            />
            <span class="step-date">{{ step.date || '待完成' }}</span>
          </div>
        </div>

        <footer class="card-foot">
          <span>交期 {{ row.delivery_date || '未设置' }}</span>
          <span class="foot-divider" />
          <span v-if="row.is_overdue" class="foot-overdue">
            逾期 {{ Math.abs(row.days_to_delivery) }} 天
          </span>
          <span v-else-if="row.days_to_delivery != null && row.days_to_delivery >= 0" class="foot-remain">
            剩余 {{ row.days_to_delivery }} 天
          </span>
          <span v-else-if="row.progress_status === 'completed'">已完成</span>
          <span v-else>—</span>
          <span class="foot-progress">完成度 {{ row.progress_percent }}%</span>
        </footer>
      </article>
    </div>
  </div>
</template>

<script setup>
import { customerLabel } from './customer'

const props = defineProps({
  rows: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
defineEmits(['select'])

const STATUS_ORDER = {
  pending: 0,
  electrical: 1,
  mechanical: 2,
  producing: 3,
  completed: 4,
}

const STATUS_COLORS = {
  pending: '#909399',
  electrical: '#409eff',
  mechanical: '#36cfc9',
  producing: '#e6a23c',
  completed: '#67c23a',
}

const formatDate = (value) => (value ? String(value).slice(0, 10) : '')

const activeIndex = (row) => STATUS_ORDER[row.progress_status] ?? 0

const accent = (row) => STATUS_COLORS[row.progress_status] || '#409eff'

const steps = (row) => [
  { key: 'plan', label: '计划', date: formatDate(row.effective_date) },
  { key: 'electrical', label: '电气', date: formatDate(row.milestones?.electrical_uploaded) },
  { key: 'mechanical', label: '机构', date: formatDate(row.milestones?.mechanical_uploaded) },
  { key: 'producing', label: '生产', date: formatDate(row.milestones?.task_created) },
  { key: 'completed', label: '发货', date: formatDate(row.milestones?.delivery_created) },
]

const fillWidth = (row) => {
  const index = activeIndex(row)
  return `${(index / (steps(row).length - 1)) * 100}%`
}
</script>

<style scoped>
.timeline-card {
  padding: 14px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
}
.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.progress-card {
  padding: 14px 18px 12px;
  border: 1px solid #edf0f5;
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
}
.progress-card:hover {
  border-color: #c6d8f2;
  box-shadow: 0 6px 18px rgb(31 95 191 / 8%);
  transform: translateY(-1px);
}
.card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}
.head-main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.plan-number {
  color: #303133;
  font-size: 14px;
  font-weight: 700;
}
.status-tag {
  padding: 1px 8px;
  color: var(--accent);
  font-size: 12px;
  background: rgb(64 158 255 / 8%);
  border-radius: 10px;
}
.head-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 5px;
  max-width: 58%;
  color: #909399;
  font-size: 12px;
  text-align: right;
}
.meta-sep { color: #dcdfe6; }
.stepper {
  position: relative;
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  min-width: 460px;
  padding: 0 4px;
}
.stepper-line {
  position: absolute;
  top: 33px;
  right: 10%;
  left: 10%;
  height: 4px;
  overflow: hidden;
  background: #ebeef5;
  border-radius: 2px;
}
.stepper-fill {
  display: block;
  height: 100%;
  background: var(--accent);
  border-radius: inherit;
  transition: width 0.3s ease;
}
.step {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 0;
}
.step-label {
  height: 18px;
  color: #c0c4cc;
  font-size: 12px;
  line-height: 18px;
  white-space: nowrap;
}
.step-dot {
  width: 14px;
  height: 14px;
  margin: 10px 0 8px;
  background: #e4e7ed;
  border: 3px solid #fff;
  border-radius: 50%;
  box-shadow: 0 0 0 1px #dcdfe6;
  cursor: pointer;
  transition: transform 0.15s, box-shadow 0.15s;
}
.step-dot:hover,
.step-dot:focus-visible {
  outline: none;
  box-shadow: 0 0 0 4px rgb(64 158 255 / 18%);
  transform: scale(1.2);
}
.step-date {
  overflow: hidden;
  max-width: 100%;
  color: #c0c4cc;
  font-size: 10px;
  line-height: 16px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.step.done .step-label,
.step.current .step-label {
  color: #606266;
}
.step.current .step-label,
.step.current .step-date {
  color: var(--accent);
  font-weight: 600;
}
.step.done .step-dot,
.step.current .step-dot {
  background: var(--accent);
  box-shadow: 0 0 0 1px var(--accent);
}
.step.current .step-dot {
  box-shadow: 0 0 0 4px rgb(64 158 255 / 16%);
}
.step.done .step-date {
  color: #909399;
}
.step.future .step-date {
  color: #c0c4cc;
}
.card-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding-top: 12px;
  margin-top: 2px;
  color: #909399;
  font-size: 12px;
  border-top: 1px dashed #f0f2f5;
}
.foot-divider {
  width: 1px;
  height: 11px;
  background: #e4e7ed;
}
.foot-overdue { color: #f56c6c; }
.foot-remain { color: #67c23a; }
.foot-progress {
  margin-left: auto;
  color: #606266;
  font-weight: 600;
}
@media (max-width: 700px) {
  .card-head { flex-direction: column; }
  .head-meta {
    justify-content: flex-start;
    max-width: 100%;
    text-align: left;
  }
  .timeline-list { overflow-x: auto; }
  .progress-card { min-width: 540px; }
}
</style>
