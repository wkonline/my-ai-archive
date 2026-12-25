<template>
  <el-card shadow="hover" class="insight-card">
    <template #header>
      <div class="insight-head">
        <span class="insight-title">
          <el-icon v-if="icon"><component :is="icon" /></el-icon>
          {{ title }}
        </span>
        <span v-if="badge" class="insight-badge">{{ badge }}</span>
      </div>
    </template>
    <div v-if="value !== undefined && value !== null && value !== ''" class="insight-metric">
      <span class="insight-value">{{ value }}</span>
      <span v-if="unit" class="insight-unit">{{ unit }}</span>
    </div>
    <div v-if="subtitle" class="insight-sub">{{ subtitle }}</div>
    <div class="insight-body">
      <slot />
    </div>
  </el-card>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  value: { type: [String, Number], default: '' },
  unit: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  badge: { type: String, default: '' },
  icon: { type: [Object, Function], default: null },
})
</script>

<style scoped>
.insight-card {
  height: 100%;
  border-top: 3px solid var(--navy-500);
}
.insight-card :deep(.el-card__header) {
  padding: 10px 14px !important;
}
.insight-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.insight-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}
.insight-badge {
  flex: none;
  padding: 1px 7px;
  border-radius: 10px;
  font-size: 11px;
  color: var(--navy-600);
  background: var(--navy-50);
}
.insight-metric {
  display: flex;
  align-items: baseline;
  gap: 4px;
  line-height: 1.1;
}
.insight-value {
  font-size: 26px;
  font-weight: 700;
  color: var(--text-main);
  letter-spacing: -0.5px;
}
.insight-unit {
  font-size: 12px;
  color: var(--text-dim);
}
.insight-sub {
  margin-top: 5px;
  min-height: 18px;
  font-size: 12px;
  color: var(--text-dim);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.insight-body {
  margin-top: 4px;
}
</style>
