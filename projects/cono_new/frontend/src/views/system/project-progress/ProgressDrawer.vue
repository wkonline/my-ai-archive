<template>
  <el-drawer v-model="visible" size="480px" :with-header="false">
    <div v-if="project" class="drawer-body">
      <div class="drawer-head">
        <div class="head-main">
          <h3>{{ project.plan_number }}</h3>
          <div class="head-sub">
            {{ customerLabel(project) }}
            <el-tag v-if="!project.has_contract" size="small" type="warning" effect="plain">
              未关联合同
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
        <el-descriptions-item label="产品名称">{{ project.productcategory_name }}</el-descriptions-item>
        <el-descriptions-item label="产品型号">{{ project.product_model }}</el-descriptions-item>
        <el-descriptions-item label="数量">{{ project.quantity }} {{ project.unit_display }}</el-descriptions-item>
        <el-descriptions-item label="负责人">{{ project.production_man_name || '—' }}</el-descriptions-item>
        <el-descriptions-item label="生效日期">{{ project.effective_date || '—' }}</el-descriptions-item>
        <el-descriptions-item label="交货日期">{{ project.delivery_date || '—' }}</el-descriptions-item>
      </el-descriptions>

      <div class="section-title">进度里程碑</div>
      <div class="milestone-list">
        <div
          v-for="item in milestoneList"
          :key="item.key"
          class="milestone-item"
          :class="{ done: item.date }"
        >
          <span class="milestone-dot" :style="{ background: item.date ? item.color : '#dcdfe6' }" />
          <div class="milestone-content">
            <div class="milestone-label">{{ item.label }}</div>
            <div class="milestone-date">{{ formatDate(item.date) || '待完成' }}</div>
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
  pending: 'info',
  electrical: 'primary',
  mechanical: 'warning',
  producing: 'warning',
  completed: 'success',
}[status] || 'info')

const milestoneList = computed(() => {
  const milestones = props.project?.milestones || {}
  return [
    { key: 'plan_created', label: '生产计划制定', color: '#909399', date: milestones.plan_created },
    { key: 'bom_confirmed', label: '生产BOM确认', color: '#909399', date: milestones.bom_confirmed },
    { key: 'electrical_uploaded', label: '电气图纸确认', color: '#409eff', date: milestones.electrical_uploaded },
    { key: 'mechanical_uploaded', label: '机械图纸确认', color: '#36cfc9', date: milestones.mechanical_uploaded },
    { key: 'task_created', label: '采购确认 / 派任务单', color: '#e6a23c', date: milestones.task_created },
    { key: 'delivery_created', label: '客户发货', color: '#67c23a', date: milestones.delivery_created },
  ]
})

const formatDate = (value) => (value ? String(value).slice(0, 10) : '')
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
.milestone-list {
  padding-left: 6px;
}
.milestone-item {
  position: relative;
  display: flex;
  gap: 12px;
  min-height: 48px;
  padding-bottom: 10px;
}
.milestone-item::before {
  position: absolute;
  top: 13px;
  bottom: 0;
  left: 4px;
  width: 1px;
  background: #ebeef5;
  content: '';
}
.milestone-item:last-child::before { display: none; }
.milestone-dot {
  position: relative;
  z-index: 1;
  flex: 0 0 9px;
  width: 9px;
  height: 9px;
  margin-top: 4px;
  border: 2px solid #fff;
  border-radius: 50%;
  box-shadow: 0 0 0 1px #dcdfe6;
}
.milestone-content { flex: 1; }
.milestone-label { color: #303133; font-size: 13px; }
.milestone-date { margin-top: 3px; color: #909399; font-size: 11px; }
.milestone-item.done .milestone-label { font-weight: 600; }
.missing-alert { margin-top: 14px; }
.drawer-actions {
  display: flex;
  gap: 8px;
  margin-top: 22px;
  padding-top: 14px;
  border-top: 1px solid #ebeef5;
}
</style>
