<template>
  <el-card shadow="never" class="filter-card">
    <template #header>
      <div class="filter-head">
        <span class="filter-title"><el-icon><Search /></el-icon> {{ title }}</span>
        <div class="filter-actions">
          <el-link v-if="resettable" type="primary" :underline="false" @click="$emit('reset')">
            <el-icon><Refresh /></el-icon>&nbsp;清空条件
          </el-link>
          <el-link type="primary" :underline="false" @click="open = !open">
            <el-icon><ArrowUp v-if="open" /><ArrowDown v-else /></el-icon>&nbsp;{{ open ? '收起' : '展开' }}
          </el-link>
        </div>
      </div>
    </template>
    <el-collapse-transition>
      <div v-show="open">
        <slot />
      </div>
    </el-collapse-transition>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { ArrowDown, ArrowUp, Refresh, Search } from '@element-plus/icons-vue'

defineProps({
  title: { type: String, default: '检索条件' },
  resettable: { type: Boolean, default: true },
})
defineEmits(['reset'])

const open = ref(true)
</script>

<style scoped>
.filter-card { margin-bottom: 12px; }
.filter-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.filter-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}
.filter-actions { display: inline-flex; align-items: center; gap: 12px; }
.filter-actions .el-link { font-size: 13px; }
.filter-actions .el-link + .el-link { margin-left: 0; }
</style>
