<template>
  <div>
    <div class="config-toolbar">
      <span class="config-title">{{ title }}</span>
      <el-button v-if="canEdit" type="primary" size="small" @click="openAdd">
        <el-icon><Plus /></el-icon>&nbsp;新增
      </el-button>
    </div>
    <el-table :data="list" stripe border v-loading="loading" size="small">
      <el-table-column v-for="col in columns" :key="col.prop" :prop="col.prop" :label="col.label" :width="col.width" :min-width="col.minWidth" show-overflow-tooltip>
        <template #default="{ row }">
          <el-tag v-if="col.type === 'active'" :type="row.is_active ? 'success' : 'info'" size="small">
            {{ row.is_active ? '启用' : '停用' }}
          </el-tag>
          <span v-else>{{ row[col.prop] ?? '-' }}</span>
        </template>
      </el-table-column>
      <el-table-column v-if="canEdit" label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
          <el-button v-if="row.is_active" link type="danger" size="small" @click="disable(row)">停用</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialogVisible" :title="form.id ? `编辑${title}` : `新增${title}`" width="560px" destroy-on-close>
      <el-form :model="form" label-width="110px">
        <el-form-item v-for="field in fields" :key="field.prop" :label="field.label" :required="field.required">
          <el-select v-if="field.type === 'select'" v-model="form[field.prop]" filterable style="width:100%" :placeholder="field.placeholder || `请选择${field.label}`">
            <el-option v-for="item in field.options || []" :key="item.value ?? item.code ?? item.id" :label="item.label ?? item.name" :value="item.value ?? item.code ?? item.id" />
          </el-select>
          <el-input-number v-else-if="field.type === 'number'" v-model="form[field.prop]" :min="field.min ?? 0" :max="field.max" controls-position="right" style="width:100%" />
          <el-switch v-else-if="field.type === 'switch'" v-model="form[field.prop]" />
          <el-input v-else-if="field.type === 'textarea'" v-model="form[field.prop]" type="textarea" :rows="3" />
          <el-input v-else v-model="form[field.prop]" :placeholder="field.placeholder || `请输入${field.label}`" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import request from '../../api/request'
import { hasPerm } from '../../utils/perm'

const props = defineProps({
  title: { type: String, required: true },
  endpoint: { type: String, required: true },
  columns: { type: Array, default: () => [] },
  fields: { type: Array, default: () => [] },
  defaults: { type: Object, default: () => ({}) },
  extraParams: { type: Object, default: () => ({}) },
})
const emit = defineEmits(['changed'])
const list = ref([])
const loading = ref(false)
const saving = ref(false)
const dialogVisible = ref(false)
const form = reactive({})
const canEdit = computed(() => hasPerm('power_config_edit'))

const fetchList = async () => {
  loading.value = true
  try {
    const data = await request.get(props.endpoint, {
      params: { page_size: 500, ...props.extraParams },
      silent: true,
    })
    list.value = Array.isArray(data) ? data : (data.results || [])
  } finally { loading.value = false }
}

const resetForm = (row = null) => {
  Object.keys(form).forEach(key => delete form[key])
  Object.assign(form, props.defaults, row || {})
  if (!row) form.is_active = true
}

const openAdd = () => { resetForm(); dialogVisible.value = true }
const openEdit = (row) => { resetForm({ ...row }); dialogVisible.value = true }

const save = async () => {
  for (const field of props.fields) {
    if (field.required && (form[field.prop] === '' || form[field.prop] === null || form[field.prop] === undefined)) {
      ElMessage.warning(`请填写${field.label}`)
      return
    }
  }
  saving.value = true
  try {
    const payload = { ...form }
    if (form.id) await request.put(`${props.endpoint}${form.id}/`, payload)
    else await request.post(props.endpoint, payload)
    ElMessage.success('保存成功，配置已立即生效')
    dialogVisible.value = false
    await fetchList()
    emit('changed')
  } finally { saving.value = false }
}

const disable = async (row) => {
  try {
    await ElMessageBox.confirm(`确定停用「${row.name || row.code || row.id}」吗？停用后历史记录不受影响。`, '停用确认', {
      type: 'warning', confirmButtonText: '停用', cancelButtonText: '取消',
    })
  } catch { return }
  try {
    await request.delete(`${props.endpoint}${row.id}/`)
    ElMessage.success('已停用')
    await fetchList()
    emit('changed')
  } catch { /* 拦截器已提示 */ }
}

watch(() => props.extraParams, fetchList, { deep: true })
onMounted(fetchList)
defineExpose({ fetchList })
</script>

<style scoped>
.config-toolbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.config-title { font-size: 14px; font-weight: 600; color: var(--text-main); }
</style>
