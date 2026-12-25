<template>
  <el-drawer v-model="visible" size="620px" :with-header="false">
    <div v-if="project" class="drawer-body">
      <div class="drawer-head">
        <div class="head-main">
          <h3>{{ project.project_number }}</h3>
          <div class="head-sub">
            {{ customerLabel(project) }}
            <el-tag v-if="!project.has_contract" size="small" type="warning" effect="plain">
              未关联合同
            </el-tag>
            <el-tag size="small" type="info" effect="plain">
              {{ project.product_count }} 个产品
            </el-tag>
          </div>
        </div>
        <el-tag :type="statusType(project.progress_status)" effect="dark">
          {{ project.progress_status_display }}
        </el-tag>
      </div>

      <div class="progress-block">
        <div class="progress-title">
          <span>项目完成度</span>
          <strong>{{ project.progress_percent }}%</strong>
        </div>
        <el-progress
          :percentage="project.progress_percent"
          :status="project.progress_status === 'completed' ? 'success' : ''"
          :stroke-width="10"
          :show-text="false"
        />
      </div>

      <el-descriptions :column="2" border size="small" class="info-grid">
        <el-descriptions-item label="生效日期">{{ project.effective_date || '—' }}</el-descriptions-item>
        <el-descriptions-item label="计划交期">{{ project.delivery_date || '—' }}</el-descriptions-item>
        <el-descriptions-item label="实际发货">{{ project.actual_delivery || '—' }}</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ project.production_man_name || '—' }}</el-descriptions-item>
      </el-descriptions>

      <div class="section-title">项目阶段</div>
      <div class="phase-list">
        <div v-for="phase in project.phases" :key="phase.key" class="phase-card">
          <div class="phase-head">
            <span class="phase-name">{{ phase.label }}</span>
            <el-tag :type="phase.done ? 'success' : 'info'" size="small" effect="plain">
              {{ phase.done ? '已完成' : '进行中' }}
            </el-tag>
          </div>
          <div v-for="stage in phase.stages" :key="stage.code" class="stage-row">
            <span class="stage-name">{{ stage.label }}</span>
            <span class="stage-date">{{ formatDate(stage.date) || '待完成' }}</span>
            <el-tag v-if="stage.status === 'skipped'" size="small" type="info" effect="plain">不适用</el-tag>
            <el-tag v-else-if="stage.auto" size="small" type="info" effect="plain">自动</el-tag>
            <el-tag v-else :type="stage.done ? 'success' : 'info'" size="small" effect="plain">
              {{ stage.done ? '已完成' : '待处理' }}
            </el-tag>
          </div>
          <div v-if="!phase.stages.length" class="stage-row">
            <span class="stage-name">{{ phaseProductLabel(phase) }}</span>
            <span class="stage-date">{{ phase.products.filter(item => item.done).length }}/{{ phase.products.length }}</span>
            <el-tag :type="phase.done ? 'success' : 'info'" size="small" effect="plain">
              {{ phase.done ? '已完成' : phasePendingLabel(phase) }}
            </el-tag>
          </div>
          <div v-if="phase.products?.length" class="phase-products">
            <span
              v-for="item in phase.products"
              :key="item.id"
              class="phase-product"
              :class="{ done: item.done }"
            >
              {{ item.label || item.plan_number }} {{ item.done ? '✓' : '待' }}
            </span>
          </div>
        </div>
      </div>

      <div class="section-title">产品明细</div>
      <div class="product-list">
        <div v-for="product in project.products" :key="product.id" class="product-card">
          <div class="product-head">
            <div>
              <div class="product-name">{{ product.productcategory_name }} / {{ product.product_model }}</div>
              <div class="product-meta">
                {{ product.plan_number }} · {{ product.quantity }} {{ product.unit_display }} · 已发 {{ product.delivered_quantity }}
              </div>
            </div>
            <span class="product-percent">{{ product.progress_percent }}%</span>
          </div>
          <div class="product-stages">
            <span
              v-for="stage in product.stages"
              :key="stage.code"
              class="product-stage"
              :class="{ done: stage.done }"
            >
              {{ stage.label }}
              <em>{{ stage.done ? (formatDate(stage.date) || '已完成') : '待完成' }}</em>
            </span>
          </div>
        </div>
      </div>

      <el-alert
        v-if="project.missing_items?.length"
        class="missing-alert"
        type="warning"
        :closable="false"
        show-icon
        :title="`当前缺少：${project.missing_items.join('、')}`"
      />

      <div class="drawer-actions">
        <el-button
          type="primary"
          :disabled="!project.contract_id"
          @click="$emit('view-files')"
        >
          <el-icon><FolderOpened /></el-icon>&nbsp;查看项目资料
        </el-button>
        <el-button @click="visible = false">关闭</el-button>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { computed } from 'vue'
import { FolderOpened } from '@element-plus/icons-vue'
import { customerLabel } from './customer'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  project: { type: Object, default: null },
})
const emit = defineEmits(['update:modelValue', 'view-files'])

const visible = computed({
  get: () => props.modelValue,
  set: value => emit('update:modelValue', value),
})

const statusType = (status) => ({
  plan: 'info',
  preparation: 'primary',
  purchase: 'warning',
  production: 'warning',
  packaging: 'warning',
  shipping: 'success',
  completed: 'success',
}[status] || 'info')

const formatDate = (value) => (value ? String(value).slice(0, 10) : '')

const phaseProductLabel = (phase) => ({
  production: '产品生产',
  packaging: '产品包装入库',
  shipping: '产品发货',
}[phase.key] || '产品完成')

const phasePendingLabel = (phase) => (
  phase.key === 'shipping' ? '入库待发' : '待完成'
)
</script>

<style scoped>
.drawer-body { padding: 4px 6px 20px; }
.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid #ebeef5;
}
.head-main h3 {
  margin: 0;
  color: #303133;
  font-size: 18px;
}
.head-sub {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  color: #909399;
  font-size: 12px;
}
.progress-block {
  padding: 16px 0 12px;
}
.progress-title {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  color: #606266;
  font-size: 12px;
}
.progress-title strong { color: #303133; font-size: 14px; }
.info-grid { margin-top: 4px; }
.section-title {
  margin: 20px 0 10px;
  color: #303133;
  font-size: 13px;
  font-weight: 600;
}
.phase-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.phase-card {
  padding: 10px 12px;
  background: #fafcff;
  border: 1px solid #edf2f9;
  border-radius: 8px;
}
.phase-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}
.phase-name {
  color: #303133;
  font-size: 13px;
  font-weight: 600;
}
.stage-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
  color: #606266;
  font-size: 12px;
}
.stage-name { flex: 1; }
.stage-date { color: #a8abb2; font-size: 11px; }
.phase-products {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding-top: 6px;
  margin-top: 4px;
  border-top: 1px dashed #e4eefc;
}
.phase-product {
  padding: 1px 7px;
  color: #909399;
  font-size: 11px;
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 9px;
}
.phase-product.done { color: #67c23a; border-color: #c2e7b0; }
.product-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.product-card {
  padding: 10px 12px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
}
.product-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}
.product-name { color: #303133; font-size: 13px; font-weight: 600; }
.product-meta { margin-top: 3px; color: #909399; font-size: 11px; }
.product-percent { color: #1f5fbf; font-size: 13px; font-weight: 700; }
.product-stages {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.product-stage {
  padding: 3px 8px;
  color: #909399;
  font-size: 11px;
  background: #f5f7fa;
  border-radius: 5px;
}
.product-stage em {
  margin-left: 4px;
  font-style: normal;
  color: #c0c4cc;
}
.product-stage.done { color: #67c23a; background: #f0f9eb; }
.product-stage.done em { color: #67c23a; }
.missing-alert { margin-top: 14px; }
.drawer-actions {
  display: flex;
  gap: 8px;
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px solid #ebeef5;
}
</style>
