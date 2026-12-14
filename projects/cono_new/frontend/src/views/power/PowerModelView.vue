<template>
  <div>
    <div class="page-head">
      <h2>电源型号选型</h2>
      <div class="page-actions">
        <el-button @click="goHistory"><el-icon><List /></el-icon>&nbsp;历史记录</el-button>
        <el-button v-if="canConfig" @click="goConfig"><el-icon><Setting /></el-icon>&nbsp;规则配置</el-button>
      </div>
    </div>

    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      show-icon
      :closable="false"
      class="load-alert"
    />

    <div v-else v-loading="loading" class="power-layout">
      <el-card shadow="never" class="form-card">
        <div class="step-bar">
          <div v-for="(item, index) in steps" :key="item" class="step-item" :class="{ active: step === index, done: step > index }">
            <span class="step-no">{{ index + 1 }}</span>
            <span>{{ item }}</span>
          </div>
        </div>

        <el-form :model="form" label-width="150px" class="power-form">
          <template v-if="step === 0">
            <el-form-item label="电源类型" required>
              <el-select v-model="form.power_type" filterable placeholder="请选择电源类型" style="width:100%">
                <el-option v-for="item in options.power_types" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
              </el-select>
            </el-form-item>
            <el-form-item label="一拖多数量" required>
              <el-input-number v-model="form.multi_count" :min="1" :max="99" controls-position="right" />
              <div class="field-hint">一拖一填 1，型号中省略；一拖多填 2 显示 2-，填 10 显示 10-。</div>
            </el-form-item>
            <el-form-item label="额定功率" required>
              <el-select
                v-model="form.rating"
                filterable
                :allow-create="allowCustomRating"
                default-first-option
                placeholder="请选择或输入整数功率"
                style="width:100%"
              >
                <el-option v-for="item in options.ratings" :key="item.code" :label="`${item.name} ${item.unit}`" :value="item.code" />
              </el-select>
              <div class="field-hint">只允许整数；多功率用 / 分隔，如 100/150。</div>
            </el-form-item>
          </template>

          <template v-if="step === 1">
            <el-form-item label="拓扑结构" required>
              <el-select v-model="form.topology" filterable placeholder="请选择拓扑结构" style="width:100%">
                <el-option v-for="item in options.topologies" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
              </el-select>
            </el-form-item>
            <el-form-item label="控制方式" required>
              <el-select v-model="form.control_mode" filterable placeholder="请选择控制方式" style="width:100%">
                <el-option v-for="item in options.control_modes" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
              </el-select>
            </el-form-item>
            <el-form-item label="最高工作频率/最大电流" required>
              <el-input v-model="form.output_value" placeholder="请输入整数" style="width:100%">
                <template #append>{{ outputUnit }}</template>
              </el-input>
              <div class="field-hint">统一整数输入，单位仅作说明，不进入型号。</div>
            </el-form-item>
            <el-form-item label="调功方式" required>
              <el-select v-model="form.regulation_mode" filterable placeholder="请选择调功方式" style="width:100%">
                <el-option v-for="item in options.regulation_modes" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
              </el-select>
            </el-form-item>
          </template>

          <template v-if="step === 2">
            <el-form-item label="应用行业" required>
              <el-select v-model="form.industry" filterable placeholder="请选择应用行业" style="width:100%" @change="onIndustryChange">
                <el-option v-for="item in options.industries" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
              </el-select>
            </el-form-item>
            <el-form-item label="附件编码" required>
              <el-select v-model="form.attachment" filterable :disabled="!form.industry" placeholder="请先选择行业" style="width:100%">
                <el-option v-for="item in attachments" :key="item.code" :label="`${item.code} ${item.name}`" :value="item.code" />
              </el-select>
              <div class="field-hint">附件编码固定两位，如 01；只显示当前行业已启用的附件。</div>
            </el-form-item>
          </template>

          <template v-if="step === 3">
            <el-form-item label="完整型号">
              <div class="model-code">{{ preview?.model_code || '请先完成前面的参数' }}</div>
            </el-form-item>
            <el-form-item label="规则版本">
              <el-tag type="info">{{ preview?.rule_version?.version_no || version?.version_no || '-' }}</el-tag>
            </el-form-item>
            <el-form-item label="备注">
              <el-input v-model="remark" type="textarea" :rows="3" maxlength="255" show-word-limit placeholder="选填" />
            </el-form-item>
            <el-form-item v-if="previewErrors.length" label="校验提示">
              <div class="error-list">
                <div v-for="item in previewErrors" :key="item" class="error-item">{{ item }}</div>
              </div>
            </el-form-item>
          </template>
        </el-form>

        <div class="footer-actions">
          <el-button :disabled="step === 0" @click="step--">上一步</el-button>
          <el-button v-if="step < 3" type="primary" @click="nextStep">下一步</el-button>
          <el-button v-else type="primary" :loading="saving" @click="saveRecord">保存记录</el-button>
        </div>
      </el-card>

      <el-card shadow="never" class="preview-card">
        <template #header>
          <div class="preview-head">
            <span><el-icon><Promotion /></el-icon>&nbsp;实时预览</span>
            <el-button link type="primary" :disabled="!preview?.model_code" @click="copyCode">复制型号</el-button>
          </div>
        </template>
        <div v-if="preview?.model_code" class="preview-code">{{ preview.model_code }}</div>
        <el-empty v-else description="完成参数后显示完整型号" :image-size="80" />
        <el-table v-if="preview?.segments?.length" :data="preview.segments" size="small" border class="segment-table">
          <el-table-column prop="field_name" label="字段" min-width="120" />
          <el-table-column prop="code" label="编码" width="90" />
          <el-table-column prop="display" label="含义" min-width="120" show-overflow-tooltip />
        </el-table>
        <div v-if="preview?.segments?.length" class="segment-tip">共 {{ preview.segments.length }} 段，单位不进入型号。</div>
      </el-card>
    </div>

    <el-dialog v-model="duplicateVisible" title="型号已存在" width="520px">
      <p>该型号已经保存过，同一型号不允许重复保存。</p>
      <div v-if="duplicateRecord" class="duplicate-box">
        <div><b>{{ duplicateRecord.model_code }}</b></div>
        <div>创建人：{{ duplicateRecord.created_by_name || '-' }}</div>
        <div>创建时间：{{ duplicateRecord.created_at || '-' }}</div>
      </div>
      <template #footer>
        <el-button @click="duplicateVisible = false">关闭</el-button>
        <el-button type="primary" @click="goHistory">查看历史</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { List, Setting, Promotion } from '@element-plus/icons-vue'
import request from '../../api/request'
import { hasPerm } from '../../utils/perm'

const router = useRouter()
const steps = ['基础参数', '结构与控制', '行业附件', '确认保存']
const step = ref(0)
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const version = ref(null)
const preview = ref(null)
const previewErrors = ref([])
const attachments = ref([])
const remark = ref('')
const duplicateVisible = ref(false)
const duplicateRecord = ref(null)
const form = reactive({
  power_type: '', multi_count: 1, rating: '', topology: '', control_mode: '',
  output_value: '', regulation_mode: '', industry: '', attachment: '',
})
const options = reactive({
  power_types: [], ratings: [], topologies: [], control_modes: [],
  regulation_modes: [], industries: [], output_parameters: [],
})
const canConfig = computed(() => hasPerm('power_config_view'))
const allowCustomRating = computed(() => options.ratings.some(item => item.allow_custom))
const outputUnit = computed(() => options.output_parameters[0]?.unit || '')
let previewTimer = null

const normalizeList = (data) => Array.isArray(data) ? data : (data?.results || [])

const load = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const data = await request.get('/power-model/bootstrap/', { silent: true })
    version.value = data.version
    Object.keys(options).forEach(key => {
      options[key] = data[key] || []
    })
    if (!options.power_types.length || !options.industries.length) {
      loadError.value = '电源型号基础配置不完整，请联系管理员检查规则配置。'
    }
  } catch (e) {
    loadError.value = e?.response?.data?.detail || '加载电源型号配置失败'
  } finally {
    loading.value = false
  }
}

const loadAttachments = async () => {
  attachments.value = []
  form.attachment = ''
  if (!form.industry) return
  try {
    const data = await request.get('/power-model/config/attachments/', {
      params: { industry: form.industry, active: 1, page_size: 500 },
      silent: true,
    })
    attachments.value = normalizeList(data)
  } catch { /* 错误由预览提示 */ }
}

const onIndustryChange = async () => {
  await loadAttachments()
  schedulePreview()
}

const refreshPreview = async () => {
  if (!form.power_type || !form.topology || !form.control_mode || !form.regulation_mode || !form.industry || !form.attachment) {
    preview.value = null
    previewErrors.value = []
    return
  }
  try {
    const data = await request.post('/power-model/preview/', form, { silent: true })
    preview.value = data
    previewErrors.value = []
  } catch (e) {
    preview.value = null
    const errors = e?.response?.data?.errors || {}
    previewErrors.value = Object.values(errors).flat().map(String)
  }
}

const schedulePreview = () => {
  clearTimeout(previewTimer)
  previewTimer = setTimeout(refreshPreview, 250)
}

const nextStep = async () => {
  if (step.value === 0) {
    if (!form.power_type) return ElMessage.warning('请选择电源类型')
    if (!form.multi_count || form.multi_count < 1) return ElMessage.warning('一拖多数量必须是正整数')
    if (!form.rating) return ElMessage.warning('请选择或填写额定功率')
  }
  if (step.value === 1) {
    if (!form.topology || !form.control_mode || !form.regulation_mode) return ElMessage.warning('请完成结构与控制参数')
    if (!form.output_value || !/^\d+$/.test(String(form.output_value))) return ElMessage.warning('最高工作频率/最大电流只允许整数')
  }
  if (step.value === 2) {
    if (!form.industry) return ElMessage.warning('请选择应用行业')
    if (!form.attachment) return ElMessage.warning('请选择附件编码')
    await refreshPreview()
    if (!preview.value?.model_code) {
      ElMessage.warning(previewErrors.value[0] || '型号参数校验未通过')
      return
    }
  }
  step.value = Math.min(step.value + 1, 3)
}

const saveRecord = async () => {
  if (!preview.value?.model_code) {
    await refreshPreview()
    if (!preview.value?.model_code) return ElMessage.warning(previewErrors.value[0] || '型号参数校验未通过')
  }
  saving.value = true
  try {
    const data = await request.post('/power-model/records/', { ...form, remark: remark.value })
    ElMessage.success('型号已保存')
    duplicateVisible.value = false
    duplicateRecord.value = data
  } catch (e) {
    if (e?.response?.status === 409) {
      duplicateRecord.value = e.response.data?.record
      duplicateVisible.value = true
    }
  } finally {
    saving.value = false
  }
}

const copyCode = async () => {
  if (!preview.value?.model_code) return
  try {
    await navigator.clipboard.writeText(preview.value.model_code)
    ElMessage.success('型号已复制')
  } catch {
    ElMessage.warning('复制失败，请手动选择型号')
  }
}

const goHistory = () => router.push('/power-model/history')
const goConfig = () => router.push('/power-model/config')

watch(form, schedulePreview, { deep: true })

onMounted(async () => {
  await load()
  if (form.industry) await loadAttachments()
})
</script>

<style scoped>
.load-alert { margin-bottom: 12px; }
.power-layout { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(320px, 0.75fr); gap: 16px; align-items: start; }
.form-card, .preview-card { width: 100%; }
.step-bar { display: flex; gap: 8px; margin-bottom: 24px; flex-wrap: wrap; }
.step-item { display: flex; align-items: center; gap: 6px; color: #909399; font-size: 13px; padding: 6px 10px; border-radius: 20px; background: #f5f7fa; }
.step-item.active { color: #0078e0; background: #e8f3ff; font-weight: 600; }
.step-item.done { color: #67c23a; background: #f0f9eb; }
.step-no { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 50%; background: currentColor; color: #fff; font-size: 12px; }
.power-form { max-width: 720px; }
.field-hint { width: 100%; color: #909399; font-size: 12px; line-height: 1.5; margin-top: 4px; }
.model-code { font-size: 22px; font-weight: 700; color: #0078e0; letter-spacing: 1px; word-break: break-all; }
.footer-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 20px; padding-top: 16px; border-top: 1px solid #e4e7ed; }
.preview-head { display: flex; align-items: center; justify-content: space-between; font-weight: 600; }
.preview-code { font-size: 22px; font-weight: 700; color: #0078e0; word-break: break-all; padding: 14px 0 18px; }
.segment-table { margin-top: 4px; }
.segment-tip { margin-top: 8px; color: #909399; font-size: 12px; }
.error-list { color: #f56c6c; font-size: 13px; }
.error-item { line-height: 1.7; }
.duplicate-box { margin-top: 12px; padding: 12px; border-radius: 8px; background: #f5f7fa; line-height: 1.8; }
@media (max-width: 900px) {
  .power-layout { grid-template-columns: 1fr; }
  .power-form { max-width: none; }
}
</style>
