<template>
  <div>
    <div class="page-head">
      <h2>电源型号规则配置</h2>
      <div class="page-actions">
        <el-button @click="$router.push('/power-model')"><el-icon><Back /></el-icon>&nbsp;返回选型</el-button>
      </div>
    </div>

    <el-alert
      title="配置保存后立即生效，并自动生成一个规则版本；历史型号仍保留原版本。删除按钮统一为停用。"
      type="info"
      show-icon
      :closable="false"
      class="config-alert"
    />

    <el-tabs v-model="group" type="border-card">
      <el-tab-pane label="基础参数" name="base">
        <el-tabs v-model="baseTab" tab-position="left" class="sub-tabs">
          <el-tab-pane label="电源类型" name="types">
            <PowerConfigTable title="电源类型" endpoint="/power-model/config/power-types/" :columns="typeColumns" :fields="typeFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="一拖多规则" name="multi">
            <PowerConfigTable title="一拖多规则" endpoint="/power-model/config/multi-rules/" :columns="multiColumns" :fields="multiFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="额定功率" name="ratings">
            <PowerConfigTable title="额定功率" endpoint="/power-model/config/ratings/" :columns="ratingColumns" :fields="ratingFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="拓扑结构" name="topologies">
            <PowerConfigTable title="拓扑结构" endpoint="/power-model/config/topologies/" :columns="commonColumns" :fields="commonFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="控制方式" name="controls">
            <PowerConfigTable title="控制方式" endpoint="/power-model/config/control-modes/" :columns="commonColumns" :fields="commonFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="频率/电流参数" name="outputs">
            <PowerConfigTable title="频率/电流参数" endpoint="/power-model/config/output-parameters/" :columns="outputColumns" :fields="outputFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="调功方式" name="regulations">
            <PowerConfigTable title="调功方式" endpoint="/power-model/config/regulation-modes/" :columns="commonColumns" :fields="commonFields" @changed="onConfigChanged" />
          </el-tab-pane>
        </el-tabs>
      </el-tab-pane>

      <el-tab-pane label="行业附件" name="industry">
        <el-tabs v-model="industryTab" tab-position="left" class="sub-tabs">
          <el-tab-pane label="应用行业" name="industries">
            <PowerConfigTable title="应用行业" endpoint="/power-model/config/industries/" :columns="commonColumns" :fields="commonFields" @changed="onConfigChanged" />
          </el-tab-pane>
          <el-tab-pane label="行业附件" name="attachments">
            <div class="attachment-filter">
              <span>当前行业：</span>
              <el-select v-model="attachmentIndustry" clearable filterable placeholder="全部行业" style="width:260px">
                <el-option v-for="item in industries" :key="item.code" :label="`${item.name} (${item.code})`" :value="item.code" />
              </el-select>
              <span class="field-hint">不选行业时显示全部附件。</span>
            </div>
            <PowerConfigTable
              ref="attachmentTable"
              title="行业附件"
              endpoint="/power-model/config/attachments/"
              :columns="attachmentColumns"
              :fields="attachmentFields"
              :extra-params="attachmentParams"
              :defaults="attachmentDefaults"
              @changed="onConfigChanged"
            />
          </el-tab-pane>
        </el-tabs>
      </el-tab-pane>

      <el-tab-pane label="规则与版本" name="rules">
        <el-tabs v-model="ruleTab" tab-position="left" class="sub-tabs">
          <el-tab-pane label="型号组成规则" name="rule">
            <div class="config-toolbar">
              <span class="config-title">型号组成规则</span>
              <el-button v-if="canEdit" type="primary" size="small" @click="openRule()"><el-icon><Plus /></el-icon>&nbsp;新增字段</el-button>
            </div>
            <el-table :data="rules" stripe border size="small" v-loading="rulesLoading">
              <el-table-column prop="sequence" label="顺序" width="70" />
              <el-table-column prop="field_key" label="字段标识" width="150" />
              <el-table-column prop="field_name" label="名称" min-width="150" />
              <el-table-column prop="data_source" label="数据来源" width="130" />
              <el-table-column label="必填" width="70" align="center">
                <template #default="{ row }">{{ row.is_required ? '是' : '否' }}</template>
              </el-table-column>
              <el-table-column label="编码" width="70" align="center">
                <template #default="{ row }">{{ row.is_encoded ? '是' : '否' }}</template>
              </el-table-column>
              <el-table-column label="启用" width="80" align="center">
                <template #default="{ row }"><el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '启用' : '停用' }}</el-tag></template>
              </el-table-column>
              <el-table-column v-if="canEdit" label="操作" width="140" fixed="right">
                <template #default="{ row }">
                  <el-button link type="primary" size="small" @click="openRule(row)">编辑</el-button>
                  <el-button v-if="row.is_active" link type="danger" size="small" @click="disableRule(row)">停用</el-button>
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="版本历史" name="versions">
            <el-table :data="versions" stripe border size="small" v-loading="versionsLoading">
              <el-table-column prop="version_no" label="版本" width="100" />
              <el-table-column label="当前" width="80" align="center">
                <template #default="{ row }"><el-tag v-if="row.is_current" type="success" size="small">当前</el-tag></template>
              </el-table-column>
              <el-table-column prop="change_note" label="变更说明" min-width="220" show-overflow-tooltip />
              <el-table-column prop="created_by_name" label="创建人" width="110" />
              <el-table-column prop="created_at" label="创建时间" width="170" />
              <el-table-column label="操作" width="100">
                <template #default="{ row }"><el-button link type="primary" size="small" @click="openVersion(row)">查看快照</el-button></template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane v-if="canAudit" label="操作日志" name="audit">
            <el-table :data="auditLogs" stripe border size="small" v-loading="auditLoading">
              <el-table-column prop="operator_name" label="操作人" width="110" />
              <el-table-column prop="operation_type" label="操作" width="90" />
              <el-table-column prop="target_type" label="对象" width="120" />
              <el-table-column prop="target_id" label="对象 ID" width="90" />
              <el-table-column prop="created_at" label="时间" width="170" />
              <el-table-column label="变更" width="100">
                <template #default="{ row }"><el-button link type="primary" size="small" @click="openAudit(row)">查看</el-button></template>
              </el-table-column>
            </el-table>
          </el-tab-pane>
        </el-tabs>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="ruleDialog" :title="ruleForm.id ? '编辑型号规则' : '新增型号规则'" width="700px" destroy-on-close>
      <el-form :model="ruleForm" label-width="110px">
        <el-row :gutter="16">
          <el-col :span="12"><el-form-item label="字段标识" required><el-input v-model="ruleForm.field_key" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="字段名称" required><el-input v-model="ruleForm.field_name" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="顺序"><el-input-number v-model="ruleForm.sequence" :min="1" controls-position="right" style="width:100%" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="数据来源" required>
            <el-select v-model="ruleForm.data_source" style="width:100%">
              <el-option v-for="item in dataSources" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item></el-col>
          <el-col :span="12"><el-form-item label="进入型号"><el-switch v-model="ruleForm.is_encoded" /></el-form-item></el-col>
          <el-col :span="12"><el-form-item label="必填"><el-switch v-model="ruleForm.is_required" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="格式规则"><el-input v-model="ruleFormatText" type="textarea" :rows="4" placeholder='JSON，如 {"value":"CN"}' /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="适用条件"><el-input v-model="ruleConditionText" type="textarea" :rows="3" placeholder='JSON，可空' /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="输入提示"><el-input v-model="ruleForm.placeholder" /></el-form-item></el-col>
          <el-col :span="24"><el-form-item label="帮助说明"><el-input v-model="ruleForm.help_text" /></el-form-item></el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="ruleDialog = false">取消</el-button>
        <el-button type="primary" :loading="ruleSaving" @click="saveRule">保存并生效</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="jsonDialog" :title="jsonTitle" width="760px" destroy-on-close>
      <pre class="json-view">{{ jsonContent }}</pre>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Back, Plus } from '@element-plus/icons-vue'
import request from '../../api/request'
import { hasPerm } from '../../utils/perm'
import PowerConfigTable from './PowerConfigTable.vue'

const group = ref('base')
const baseTab = ref('types')
const industryTab = ref('industries')
const ruleTab = ref('rule')
const canEdit = computed(() => hasPerm('power_config_edit'))
const canAudit = computed(() => hasPerm('power_config_audit'))
const industries = ref([])
const attachmentIndustry = ref('')
const attachmentParams = computed(() => attachmentIndustry.value ? { industry: attachmentIndustry.value } : {})
const attachmentDefaults = computed(() => attachmentIndustry.value ? { industry: attachmentIndustry.value } : {})

const activeColumn = { prop: 'is_active', label: '状态', width: 80, type: 'active' }
const sortColumn = { prop: 'sort', label: '排序', width: 70 }
const commonColumns = [
  { prop: 'code', label: '编码', width: 100 },
  { prop: 'name', label: '名称', minWidth: 160 },
  { prop: 'description', label: '说明', minWidth: 180 },
  sortColumn, activeColumn,
]
const commonFields = [
  { prop: 'code', label: '编码', required: true },
  { prop: 'name', label: '名称', required: true },
  { prop: 'description', label: '说明' },
  { prop: 'sort', label: '排序', type: 'number' },
  { prop: 'is_active', label: '启用', type: 'switch' },
]
const typeColumns = commonColumns
const typeFields = commonFields
const multiColumns = [
  { prop: 'name', label: '名称', minWidth: 130 },
  { prop: 'code_format', label: '编码格式', width: 120 },
  { prop: 'min_count', label: '最小数量', width: 90 },
  { prop: 'max_count', label: '最大数量', width: 90 },
  { prop: 'omit_when_one', label: '一拖一省略', width: 100 },
  { prop: 'sort', label: '排序', width: 70 },
  activeColumn,
]
const multiFields = [
  { prop: 'name', label: '名称', required: true },
  { prop: 'code_format', label: '编码格式', required: true, placeholder: '{count}-' },
  { prop: 'min_count', label: '最小数量', type: 'number', required: true },
  { prop: 'max_count', label: '最大数量', type: 'number', required: true },
  { prop: 'omit_when_one', label: '一拖一省略', type: 'switch' },
  { prop: 'sort', label: '排序', type: 'number' },
  { prop: 'is_active', label: '启用', type: 'switch' },
]
const ratingColumns = [
  { prop: 'code', label: '编码', width: 100 },
  { prop: 'name', label: '名称', minWidth: 130 },
  { prop: 'unit', label: '单位', width: 90 },
  { prop: 'allow_custom', label: '允许自定义', width: 100 },
  sortColumn, activeColumn,
]
const ratingFields = [
  { prop: 'code', label: '编码', required: true },
  { prop: 'name', label: '名称', required: true },
  { prop: 'unit', label: '单位', required: true },
  { prop: 'allow_custom', label: '允许自定义', type: 'switch' },
  { prop: 'sort', label: '排序', type: 'number' },
  { prop: 'is_active', label: '启用', type: 'switch' },
]
const outputColumns = [
  { prop: 'parameter_type', label: '参数类型', width: 110 },
  { prop: 'name', label: '参数名称', minWidth: 160 },
  { prop: 'unit', label: '单位', width: 90 },
  { prop: 'allow_custom', label: '允许自定义', width: 100 },
  sortColumn, activeColumn,
]
const outputFields = [
  { prop: 'parameter_type', label: '参数类型', type: 'select', required: true, options: [{ value: 'frequency', label: '频率' }, { value: 'current', label: '电流' }] },
  { prop: 'name', label: '参数名称', required: true },
  { prop: 'unit', label: '单位', required: true },
  { prop: 'allow_custom', label: '允许自定义', type: 'switch' },
  { prop: 'description', label: '说明' },
  { prop: 'sort', label: '排序', type: 'number' },
  { prop: 'is_active', label: '启用', type: 'switch' },
]
const attachmentColumns = [
  { prop: 'industry_code', label: '行业', width: 80 },
  { prop: 'code', label: '附件编码', width: 90 },
  { prop: 'name', label: '附件名称', minWidth: 220 },
  { prop: 'sort', label: '排序', width: 70 },
  activeColumn,
]
const attachmentFields = computed(() => [
  { prop: 'industry', label: '所属行业', type: 'select', required: true, options: industries.value.map(item => ({ value: item.id, label: `${item.name} (${item.code})` })) },
  { prop: 'code', label: '附件编码', required: true, placeholder: '两位，如 01' },
  { prop: 'name', label: '附件名称', required: true },
  { prop: 'description', label: '说明' },
  { prop: 'sort', label: '排序', type: 'number' },
  { prop: 'is_active', label: '启用', type: 'switch' },
])

const rules = ref([])
const rulesLoading = ref(false)
const ruleDialog = ref(false)
const ruleSaving = ref(false)
const ruleForm = reactive({})
const ruleFormatText = ref('{}')
const ruleConditionText = ref('{}')
const dataSources = [
  { value: 'constant', label: '固定值' },
  { value: 'power_type', label: '电源类型' },
  { value: 'multi_rule', label: '一拖多数量' },
  { value: 'rating', label: '额定功率' },
  { value: 'topology', label: '拓扑结构' },
  { value: 'control_mode', label: '控制方式' },
  { value: 'output_parameter', label: '输出参数' },
  { value: 'regulation_mode', label: '调功方式' },
  { value: 'industry', label: '应用行业' },
  { value: 'industry_attachment', label: '行业附件' },
  { value: 'manual', label: '手工输入' },
]
const versions = ref([])
const versionsLoading = ref(false)
const auditLogs = ref([])
const auditLoading = ref(false)
const jsonDialog = ref(false)
const jsonTitle = ref('')
const jsonContent = ref('')

const loadIndustries = async () => {
  try {
    const data = await request.get('/power-model/config/industries/', { params: { page_size: 500 }, silent: true })
    industries.value = Array.isArray(data) ? data : (data.results || [])
  } catch { /* 保持空列表 */ }
}
const loadRules = async () => {
  rulesLoading.value = true
  try {
    const data = await request.get('/power-model/config/rules/', { params: { page_size: 500 }, silent: true })
    rules.value = Array.isArray(data) ? data : (data.results || [])
  } finally { rulesLoading.value = false }
}
const loadVersions = async () => {
  versionsLoading.value = true
  try {
    const data = await request.get('/power-model/config/versions/', { params: { page_size: 100 }, silent: true })
    versions.value = Array.isArray(data) ? data : (data.results || [])
  } finally { versionsLoading.value = false }
}
const loadAudit = async () => {
  auditLoading.value = true
  try {
    const data = await request.get('/power-model/config/audit/', { params: { page_size: 100 }, silent: true })
    auditLogs.value = Array.isArray(data) ? data : (data.results || [])
  } finally { auditLoading.value = false }
}

const onConfigChanged = async () => { await loadVersions(); await loadIndustries() }

const openRule = (row = null) => {
  Object.keys(ruleForm).forEach(key => delete ruleForm[key])
  Object.assign(ruleForm, {
    field_key: '', field_name: '', sequence: 1, is_encoded: true,
    data_source: 'manual', is_required: true, placeholder: '', help_text: '',
    is_active: true, format_rule: {}, condition: {},
  }, row || {})
  ruleFormatText.value = JSON.stringify(ruleForm.format_rule || {}, null, 2)
  ruleConditionText.value = JSON.stringify(ruleForm.condition || {}, null, 2)
  ruleDialog.value = true
}
const parseJson = (text, label) => {
  try { return JSON.parse(text || '{}') } catch { throw new Error(`${label}不是合法 JSON`) }
}
const saveRule = async () => {
  let formatRule, condition
  try {
    formatRule = parseJson(ruleFormatText.value, '格式规则')
    condition = parseJson(ruleConditionText.value, '适用条件')
  } catch (e) {
    ElMessage.warning(e.message)
    return
  }
  ruleSaving.value = true
  try {
    const payload = { ...ruleForm, format_rule: formatRule, condition }
    if (ruleForm.id) await request.put(`/power-model/config/rules/${ruleForm.id}/`, payload)
    else await request.post('/power-model/config/rules/', payload)
    ElMessage.success('保存成功，配置已立即生效')
    ruleDialog.value = false
    await loadRules()
    await loadVersions()
  } finally { ruleSaving.value = false }
}
const disableRule = async (row) => {
  try {
    await ElMessageBox.confirm(`确定停用「${row.field_name}」吗？`, '停用确认', { type: 'warning' })
  } catch { return }
  await request.delete(`/power-model/config/rules/${row.id}/`)
  ElMessage.success('已停用')
  await loadRules()
  await loadVersions()
}
const openVersion = async (row) => {
  try {
    const data = await request.get(`/power-model/config/versions/${row.id}/`)
    jsonTitle.value = `规则版本 ${data.version_no}`
    jsonContent.value = JSON.stringify(data.rule_snapshot || {}, null, 2)
    jsonDialog.value = true
  } catch { /* 拦截器已提示 */ }
}
const openAudit = (row) => {
  jsonTitle.value = `${row.operation_type} ${row.target_type}`
  jsonContent.value = JSON.stringify({ before: row.before_data, after: row.after_data }, null, 2)
  jsonDialog.value = true
}

onMounted(() => { loadIndustries(); loadRules(); loadVersions(); if (canAudit.value) loadAudit() })
</script>

<style scoped>
.config-alert { margin-bottom: 12px; }
.sub-tabs { min-height: 360px; }
.attachment-filter { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.field-hint { color: #909399; font-size: 12px; }
.config-toolbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.config-title { font-size: 14px; font-weight: 600; color: var(--text-main); }
.json-view { max-height: 60vh; overflow: auto; background: #f5f7fa; padding: 12px; border-radius: 6px; font-size: 12px; line-height: 1.5; }
</style>
