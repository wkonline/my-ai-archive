<template>
  <div>
    <el-card shadow="never">
      <template #header><span class="card-title">系统设置</span></template>
      <el-form :model="form" label-width="140px" v-loading="loading">
        <el-form-item label="网站标题">
          <el-input v-model="form.site_title" maxlength="60" show-word-limit
            placeholder="科诺智能管理平台" style="width:320px" clearable />
          <div class="hint">
            显示在浏览器标签页上。留空则使用默认标题「科诺智能管理平台」。保存后刷新页面即生效。
          </div>
        </el-form-item>
        <el-form-item label="列表每页条数">
          <el-input-number v-model="form.page_size" :min="1" :max="200" :step="10"
            controls-position="right" style="width:180px" />
          <div class="hint">
            新版各列表页默认显示的行数，范围 1–200。修改后立即生效，无需重启服务。
          </div>
        </el-form-item>
      </el-form>
      <el-button type="primary" :loading="saving" @click="handleSave" style="margin-top:12px">保存</el-button>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../../api/request'
import { useSystemSettingStore } from '../../stores/systemSetting'

const form = ref({ page_size: 50, site_title: '' })
const loading = ref(false)
const saving = ref(false)
const settingStore = useSystemSettingStore()

async function fetchOne() {
  loading.value = true
  try {
    const d = await request.get('/system-setting/')
    const row = (d.results && d.results[0]) || d
    if (row) form.value = { page_size: row.page_size ?? 50, site_title: row.site_title || '' }
  } finally {
    loading.value = false
  }
}

async function handleSave() {
  saving.value = true
  try {
    await request.patch('/system-setting/1/', {
      page_size: form.value.page_size,
      site_title: form.value.site_title,
    })
    // 刷新全局缓存，其它列表页下次请求就用新值，标题也随即更新
    await settingStore.refresh()
    ElMessage.success('保存成功')
  } finally {
    saving.value = false
  }
}

onMounted(fetchOne)
</script>

<style scoped>
.card-title { font-size: 16px; font-weight: 600; color: #303133; }
.hint { margin-top: 6px; font-size: 12.5px; color: var(--text-dim, #909399); line-height: 1.5; }
</style>
