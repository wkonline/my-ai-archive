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
            <span class="plan-number">{{ row.project_number }}</span>
            <el-tag v-if="!row.has_contract" size="small" type="warning" effect="plain">
              未关联合同
            </el-tag>
            <span class="status-tag">{{ row.progress_status_display }}</span>
          </div>
          <div class="head-meta">
            <span>{{ customerLabel(row) }}</span>
            <span class="meta-sep">·</span>
            <span>{{ row.product_count }} 个产品</span>
          </div>
        </header>

        <div class="stepper-wrap">
          <div class="stepper">
            <div class="stepper-line">
              <span class="stepper-fill" :style="{ width: fillWidth(row) }" />
            </div>
            <div
              v-for="(phase, index) in row.phases"
              :key="phase.key"
              class="step"
              :class="{
                done: phase.done,
                current: index === activeIndex(row),
                future: index > activeIndex(row),
              }"
            >
              <span class="step-label">{{ phase.label }}</span>

              <div class="branch-slot branch-top">
                <div
                  v-if="topItem(phase)"
                  class="branch-item"
                  :class="itemClass(topItem(phase))"
                >
                  <span class="branch-chip">
                    {{ topItem(phase).label }}
                    <em>{{ itemState(topItem(phase)) }}</em>
                  </span>
                </div>
              </div>

              <span
                class="step-dot"
                role="button"
                tabindex="0"
                :title="`${phase.label}：${phase.done ? '已完成' : '待完成'}`"
                @click.stop="$emit('select', row)"
                @keyup.enter.stop="$emit('select', row)"
              />

              <span class="step-date">{{ phaseDate(phase) }}</span>

              <div class="branch-slot branch-bottom">
                <div
                  v-for="item in bottomItems(phase)"
                  :key="item.key"
                  class="branch-item"
                  :class="itemClass(item)"
                >
                  <span class="branch-chip">
                    {{ item.label }}
                    <em>{{ itemState(item) }}</em>
                  </span>
                </div>
              </div>
            </div>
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

defineProps({
  rows: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
defineEmits(['select'])

const STATUS_COLORS = {
  plan: '#909399',
  preparation: '#409eff',
  purchase: '#b88230',
  production: '#e6a23c',
  packaging: '#36cfc9',
  shipping: '#67c23a',
  completed: '#67c23a',
}

const formatDate = (value) => (value ? String(value).slice(0, 10) : '')

const phaseItems = (phase) => {
  const items = (phase.stages || []).map(stage => ({
    key: `stage-${stage.code}`,
    label: stage.label,
    done: stage.done,
    status: stage.status,
    auto: stage.auto,
  }))
  if (phase.products?.length) {
    const done = phase.products.filter(item => item.done).length
    items.push({
      key: `products-${phase.key}`,
      label: `产品 ${done}/${phase.products.length}`,
      done: done === phase.products.length,
      status: done === phase.products.length ? 'done' : 'pending',
      auto: false,
    })
  }
  return items
}

const topItem = (phase) => {
  const items = phaseItems(phase)
  return items.length >= 2 ? items[0] : null
}

const bottomItems = (phase) => {
  const items = phaseItems(phase)
  return items.length >= 2 ? items.slice(1) : items
}

const itemClass = (item) => ({
  done: item.done,
  skipped: item.status === 'skipped',
  auto: item.auto,
})

const itemState = (item) => {
  if (item.status === 'skipped') return '不适用'
  if (item.done) return '✓'
  return item.auto ? '待自动' : '待'
}

const phaseDate = (phase) => {
  const dates = (phase.stages || [])
    .map(item => formatDate(item.date))
    .filter(Boolean)
  if (dates.length) return dates.sort().slice(-1)[0]
  if (phase.products?.length) {
    const done = phase.products.filter(item => item.done).length
    return `${done}/${phase.products.length} 产品`
  }
  return phase.done ? '已完成' : '待完成'
}

const activeIndex = (row) => {
  if (row.progress_status === 'completed') return row.phases.length - 1
  const index = row.phases.findIndex(phase => phase.key === row.progress_status)
  return index === -1 ? 0 : index
}

const accent = (row) => STATUS_COLORS[row.progress_status] || '#409eff'

const fillWidth = (row) => {
  const index = activeIndex(row)
  return `${(index / Math.max(row.phases.length - 1, 1)) * 100}%`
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
.stepper-wrap {
  overflow-x: auto;
  padding-bottom: 2px;
}
.stepper {
  position: relative;
  display: grid;
  grid-template-columns: repeat(6, minmax(145px, 1fr));
  min-width: 900px;
  padding: 0 4px;
}
.stepper-line {
  position: absolute;
  top: 54px;
  right: calc(100% / 12);
  left: calc(100% / 12);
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
  font-size: 11px;
  line-height: 18px;
  white-space: nowrap;
}
.branch-slot {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  min-width: 0;
}
.branch-top {
  justify-content: flex-end;
  height: 28px;
  padding-bottom: 2px;
}
.branch-bottom {
  gap: 3px;
  min-height: 28px;
  padding-top: 2px;
}
.branch-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 100%;
  min-width: 0;
}
.branch-top .branch-item::after,
.branch-bottom .branch-item:first-child::before {
  width: 1px;
  height: 5px;
  background: #cfe3ff;
  content: '';
}
.branch-bottom .branch-item:first-child::before {
  margin-bottom: 1px;
}
.branch-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  max-width: 100%;
  padding: 2px 6px;
  overflow: hidden;
  color: #909399;
  font-size: 9.5px;
  line-height: 1.4;
  white-space: nowrap;
  text-overflow: ellipsis;
  background: #f5f9ff;
  border: 1px solid #e1edfb;
  border-radius: 9px;
}
.branch-chip em {
  flex: 0 0 auto;
  color: #c0c4cc;
  font-style: normal;
}
.branch-item.done .branch-chip {
  color: #606266;
  border-color: #d4ead0;
  background: #f7fcf5;
}
.branch-item.done .branch-chip em { color: #67c23a; }
.branch-item.skipped .branch-chip {
  color: #a8abb2;
  background: #fafafa;
  border-color: #ebeef5;
}
.branch-item.skipped .branch-chip em { color: #a8abb2; }
.branch-item.auto:not(.done) .branch-chip em { color: #b88230; }
.step-dot {
  width: 14px;
  height: 14px;
  margin: 0 0 8px;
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
.step.done .step-date { color: #909399; }
.step.future .step-date { color: #c0c4cc; }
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
  .progress-card { min-width: 940px; }
}
</style>
