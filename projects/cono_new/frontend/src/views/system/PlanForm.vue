<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isProjectEdit ? '编辑项目生产计划' : (isEdit ? '编辑生产计划' : '新增生产计划') }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" ref="formRef" label-width="110px">
        <el-divider content-position="left"><el-icon><Calendar /></el-icon> 生产计划信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="24">
            <el-form-item label="计划来源">
              <el-radio-group v-model="form.source" :disabled="isProjectEdit || (isEdit && !!form.contract)">
                <el-radio-button value="contract">正式合同</el-radio-button>
                <el-radio-button value="reserve">备用编号（暂无合同）</el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col v-if="form.source === 'contract'" :span="12">
            <el-form-item :label="(isEdit || isProjectEdit) ? '合同编号' : '项目'" required>
              <el-select
                v-model="form.contract"
                filterable
                placeholder="请选择项目"
                style="width:100%"
                :disabled="isProjectEdit"
                @change="onContractChange"
              >
                <el-option
                  v-for="c in contractOptions"
                  :key="c.id"
                  :label="contractLabel(c)"
                  :value="c.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col v-else :span="12">
            <el-form-item label="备用编号" required :error="reserveError">
              <el-input v-model="form.reserve_code" placeholder="例如 BY20260910"
                        :disabled="isProjectEdit || (isEdit && !!form.reserve_batch)" @input="onReserveInput" />
              <div v-if="reserveHint" class="reserve-hint" :class="reserveHint.ok ? 'ok' : 'bad'">
                {{ reserveHint.text }}
              </div>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="生效日期">
              <el-date-picker v-model="form.effective_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="货期(天)">
              <el-input-number v-model="form.lead_days" :min="1" :max="3650" :step="1"
                               controls-position="right" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="交货日期">
              <el-date-picker v-model="form.delivery_date" type="date" value-format="YYYY-MM-DD"
                              disabled style="width:100%" />
            </el-form-item>
          </el-col>

          <el-col v-if="isProjectEdit && projectQuantityChanged" :span="24">
            <el-form-item label="变更原因" required>
              <el-input v-model="form.quantity_reason" placeholder="例如：客户取消 10 台，计划量下调" />
            </el-form-item>
          </el-col>

          <template v-if="isEdit && !isProjectEdit">
            <el-col :span="12">
              <el-form-item label="产品名称" required>
                <ProductPicker
                  v-model:category="form.productcategory"
                  v-model:product="form.product"
                  :products="products"
                  :category-ids="categories.map(c => c.id)"
                  @selected="onProductPicked"
                />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="产品型号" required>
                <el-select v-model="form.product" filterable style="width:100%" @change="onProductChange">
                  <el-option v-for="p in filteredProducts" :key="p.id" :label="p.model" :value="p.id" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="行业附件">
                <div class="attachment-readonly">
                  <el-tag v-if="form.industry_attachment_name" type="success" effect="plain">
                    {{ form.industry_attachment_code ? `${form.industry_attachment_code} · ` : '' }}{{ form.industry_attachment_name }}
                  </el-tag>
                  <span v-else class="muted-cell">{{ form.product ? '未匹配到电源选型记录' : '选择产品型号后自动带出' }}</span>
                </div>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="数量" required>
                <el-input-number v-model="form.quantity" :min="1" style="width:100%" />
                <div v-if="deliveredQuantity > 0 || taskedQuantity > 0" class="reserve-hint bad">
                  已派单 {{ taskedQuantity }}、已发货 {{ deliveredQuantity }}，计划量不能小于两者较大值
                </div>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="单位">
                <el-select v-model="form.unit" style="width:100%">
                  <el-option :value="1" label="台" />
                  <el-option :value="2" label="套" />
                  <el-option :value="3" label="个" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col v-if="quantityChanged" :span="24">
              <el-form-item label="变更原因" required>
                <el-input v-model="form.quantity_reason" placeholder="例如：客户取消 10 台，计划量下调" />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="生产状态">
                <el-input :model-value="statusText" disabled />
                <div class="status-tip">状态由派单与发货数量自动推导，不能手工修改</div>
              </el-form-item>
            </el-col>
            <el-col :span="24">
              <el-form-item label="备注信息">
                <el-input v-model="form.configuration" type="textarea" :rows="3" placeholder="请输入备注信息" />
              </el-form-item>
            </el-col>
          </template>
        </el-row>

        <template v-if="!isEdit || isProjectEdit">
          <el-divider content-position="left"><el-icon><Box /></el-icon> 产品明细</el-divider>
          <div class="rows-head">
            <span class="rows-tip">
              {{ isProjectEdit
                ? '可统一修改项目下所有产品，也可添加产品行；保存后统一更新。'
                : (form.source === 'contract'
                  ? '选择项目后自动带出合同产品，可逐项调整数量、单位和备注信息。'
                  : '备用编号没有合同产品，请手动添加产品行。') }}
            </span>
            <el-button
              v-if="form.source === 'reserve' || isProjectEdit"
              class="btn-add"
              size="small"
              @click="addRow"
            >
              <el-icon><Plus /></el-icon>&nbsp;添加产品行
            </el-button>
          </div>
          <el-table
            :data="planRows"
            border
            size="small"
            v-loading="rowsLoading"
            :empty-text="rowsEmptyText"
            :row-class-name="projectRowClassName"
            class="product-rows"
          >
            <el-table-column label="产品名称" min-width="170">
              <template #default="{ row }">
                <span v-if="row.locked" class="readonly-cell">{{ row.productcategory_name || '—' }}</span>
                <ProductPicker
                  v-else
                  v-model:category="row.productcategory"
                  v-model:product="row.product"
                  :products="products"
                  :category-ids="categories.map(c => c.id)"
                  @selected="onRowProductPicked(row, $event)"
                />
              </template>
            </el-table-column>
            <el-table-column label="产品型号" min-width="150">
              <template #default="{ row }">
                <span v-if="row.locked" class="readonly-cell">{{ row.product_model || '—' }}</span>
                <el-select
                  v-else
                  v-model="row.product"
                  filterable
                  placeholder="请选择产品型号"
                  style="width:100%"
                  :disabled="!row.productcategory"
                  @change="onRowProductChange(row)"
                >
                  <el-option v-for="p in rowProducts(row)" :key="p.id" :label="p.model" :value="p.id" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="行业附件" min-width="170">
              <template #default="{ row }">
                <span v-if="row.industry_attachment_name" class="readonly-cell">
                  {{ row.industry_attachment_code ? `${row.industry_attachment_code} · ` : '' }}{{ row.industry_attachment_name }}
                </span>
                <span v-else class="muted-cell">{{ row.product ? '未匹配' : '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="数量" width="120" align="center">
              <template #default="{ row }">
                <el-input-number
                  v-model="row.quantity"
                  :min="1"
                  controls-position="right"
                  style="width:100%"
                />
              </template>
            </el-table-column>
            <el-table-column label="单位" width="90" align="center">
              <template #default="{ row }">
                <el-select v-model="row.unit" style="width:100%">
                  <el-option :value="1" label="台" />
                  <el-option :value="2" label="套" />
                  <el-option :value="3" label="个" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="生产状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.planId" size="small" :type="STATUS_TAG_TYPE[row.completed_status] || 'info'" effect="plain">
                  {{ STATUS_TEXT[row.completed_status] || '待排产' }}
                </el-tag>
                <el-tag v-else size="small" type="info" effect="plain">待排产</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="备注信息" min-width="220">
              <template #default="{ row }">
                <el-input
                  v-model="row.configuration"
                  type="textarea"
                  :rows="2"
                  placeholder="填写备注信息"
                />
              </template>
            </el-table-column>
            <el-table-column
              v-if="form.source === 'reserve' || isProjectEdit"
              label="操作"
              width="76"
              align="center"
            >
              <template #default="{ row, $index }">
                <el-button
                  class="op-btn op-delete"
                  size="small"
                  :disabled="planRows.length <= 1 || (row.planId && (row.tasked_quantity > 0 || row.delivered_quantity > 0))"
                  @click="removeRow($index, row)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="planRows.length" class="rows-summary">
            共 {{ planRows.length }} 项产品，{{ isProjectEdit ? '保存后统一更新该项目' : `保存后将生成 ${planRows.length} 条生产计划` }}。
          </div>
        </template>

        <el-divider content-position="left"><el-icon><Setting /></el-icon> 项目参数</el-divider>
        <div class="project-param-tip">
          项目参数对整个项目生效，项目下多个产品共用；行业附件按产品型号单独带出。
        </div>
        <PlanParameterPanel :params="projectParams" :cables="cables" />
      </el-form>

      <div class="footer-actions">
        <el-button @click="goBack">取消</el-button>
        <el-button type="primary" :loading="saving" :disabled="!canSave" @click="handleSave">保存</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useDictStore } from '../../stores/dictCache'
import { Box, Calendar, Delete, Plus, Setting } from '@element-plus/icons-vue'
import request from '../../api/request'
import ProductPicker from '../../components/ProductPicker.vue'
import PlanParameterPanel from './PlanParameterPanel.vue'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const isProjectEdit = computed(() => route.name === 'PlanProjectEdit')
const highlightPlanId = computed(() => Number(route.query.plan) || null)
const saving = ref(false)
const formRef = ref()
const form = reactive({
  id: null, source: 'contract', contract: null,
  reserve_code: '', reserve_batch: null,
  productcategory: null, product: null,
  quantity: 1, unit: 1, configuration: '',
  effective_date: '', lead_days: 60, delivery_date: '',
  completed_status: 1, quantity_reason: '',
  industry_attachment_name: '', industry_attachment_code: '',
})

const dateParts = (value) => {
  const text = String(value || '').slice(0, 10)
  const [year, month, day] = text.split('-').map(Number)
  return year && month && day ? [year, month, day] : null
}

const addDays = (value, days) => {
  const parts = dateParts(value)
  const amount = Number(days)
  if (!parts || !Number.isFinite(amount)) return ''
  const date = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]))
  date.setUTCDate(date.getUTCDate() + amount)
  return date.toISOString().slice(0, 10)
}

const daysBetween = (start, end) => {
  const startParts = dateParts(start)
  const endParts = dateParts(end)
  if (!startParts || !endParts) return null
  const startTime = Date.UTC(startParts[0], startParts[1] - 1, startParts[2])
  const endTime = Date.UTC(endParts[0], endParts[1] - 1, endParts[2])
  return Math.round((endTime - startTime) / 86400000)
}

const recalcDeliveryDate = () => {
  form.delivery_date = addDays(form.effective_date, form.lead_days)
}

watch([() => form.effective_date, () => form.lead_days], recalcDeliveryDate)

const localToday = () => {
  const date = new Date()
  return [
    date.getFullYear(),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0'),
  ].join('-')
}

const PROJECT_PARAMETER_DEFAULTS = {
  cabinet_color: 'RAL7035(偏白)',
  air_condition_direction: 'left',
  water_port_direction: 'left',
  display_mode: 'open',
  display_device: '10inch',
  cable_set_count: 1,
}
const projectParams = reactive({ ...PROJECT_PARAMETER_DEFAULTS })
const cables = ref([])
const originalQuantity = ref(null)
const deliveredQuantity = ref(0)
const taskedQuantity = ref(0)
const reserveError = ref('')
const reserveHint = ref(null)
let reserveTimer = null
const planRows = ref([])
const initialPlanIds = ref([])
const rowsLoading = ref(false)
let rowSeq = 0

const dictStore = useDictStore()
const PLAN_CATEGORY_IDS = [10, 20]
const PLAN_CATEGORY_NAMES = ['感应加热电源', '感应斩波电源']
const categories = computed(() => {
  // 生产计划只允许两类产品；编辑历史计划时保留当前分类，避免下拉框变空。
  const currentIds = [
    form.productcategory,
    ...planRows.value.map(row => row.productcategory),
  ].filter(Boolean)
  return dictStore.categories.filter(c => (
    PLAN_CATEGORY_IDS.includes(c.id) ||
    PLAN_CATEGORY_NAMES.some(name => (c.name || '').includes(name)) ||
    currentIds.includes(c.id)
  ))
})
const products = computed(() => dictStore.products)
const projectOptions = ref([])
const contractOptions = computed(() => (
  (isEdit.value || isProjectEdit.value) ? dictStore.contracts : projectOptions.value
))

const filteredProducts = computed(() => {
  if (!form.productcategory) return products.value
  return products.value.filter(p => p.productcategory === form.productcategory)
})

const STATUS_TEXT = { 1: '待排产', 2: '生产中', 4: '部分完成', 3: '已完成' }
const STATUS_TAG_TYPE = { 1: 'info', 2: 'warning', 4: 'warning', 3: 'success' }
const statusText = computed(() => STATUS_TEXT[form.completed_status] || '待排产')

// 计划量一旦改动就必须填原因，否则等于绕过状态推导手改状态
const quantityChanged = computed(
  () => isEdit.value && originalQuantity.value !== null && form.quantity !== originalQuantity.value)
const projectQuantityChanged = computed(() => planRows.value.some(
  row => row.planId && row.originalQuantity !== null && Number(row.quantity) !== Number(row.originalQuantity)))

const canSave = computed(() => {
  if (form.source === 'contract') return !!form.contract
  return !!form.reserve_code && !reserveError.value
})

const onProductPicked = (product) => {
  if (!product) {
    form.productcategory = null
    form.product = null
    form.industry_attachment_name = ''
    form.industry_attachment_code = ''
    return
  }
  form.productcategory = product.productcategory
  form.product = product.id
  onProductChange()
}

const onProductChange = () => { loadPowerModelInfo(form) }

const contractLabel = (contract) => (
  contract.customer_name
    ? `${contract.contract_number} · ${contract.customer_name}`
    : contract.contract_number
)

const newRow = (overrides = {}) => ({
  key: ++rowSeq,
  planId: null,
  productcategory: null,
  productcategory_name: '',
  product: null,
  product_model: '',
  quantity: 1,
  unit: 1,
  configuration: '',
  industry_attachment_name: '',
  industry_attachment_code: '',
  originalQuantity: null,
  tasked_quantity: 0,
  delivered_quantity: 0,
  completed_status: 1,
  locked: false,
  ...overrides,
})

const resetProjectParameters = () => {
  Object.assign(projectParams, PROJECT_PARAMETER_DEFAULTS)
  cables.value = []
}

const applyProjectParameters = (data) => {
  Object.assign(projectParams, {
    cabinet_color: data?.cabinet_color || PROJECT_PARAMETER_DEFAULTS.cabinet_color,
    air_condition_direction: data?.air_condition_direction || PROJECT_PARAMETER_DEFAULTS.air_condition_direction,
    water_port_direction: data?.water_port_direction || PROJECT_PARAMETER_DEFAULTS.water_port_direction,
    display_mode: data?.display_mode || PROJECT_PARAMETER_DEFAULTS.display_mode,
    display_device: data?.display_device || PROJECT_PARAMETER_DEFAULTS.display_device,
    cable_set_count: data?.cable_set_count ?? PROJECT_PARAMETER_DEFAULTS.cable_set_count,
  })
  cables.value = (data?.cables || []).map(cable => ({
    cable_type: cable.cable_type || 'load',
    specification: cable.specification || '',
    length: cable.length == null ? null : Number(cable.length),
    count: cable.count ?? 1,
    remark: cable.remark || '',
  }))
}

const projectParameterPayload = () => ({
  ...projectParams,
  cables: cables.value.map(cable => ({
    cable_type: cable.cable_type || 'load',
    specification: cable.specification || '',
    length: cable.length ?? null,
    count: cable.count ?? 1,
    remark: cable.remark || '',
  })),
})

const loadPowerModelInfo = async (target) => {
  target.industry_attachment_name = ''
  target.industry_attachment_code = ''
  if (!target.product) return
  try {
    const data = await request.get('/plan/product-power-info/', {
      params: { product: target.product }, silent: true,
    })
    target.industry_attachment_name = data.industry_attachment_name || ''
    target.industry_attachment_code = data.industry_attachment_code || ''
  } catch {}
}

const resetRows = () => {
  planRows.value = []
  rowSeq = 0
}

const addRow = () => { planRows.value.push(newRow()) }

const projectRowClassName = ({ row }) => (
  highlightPlanId.value && row.planId === highlightPlanId.value ? 'highlight-row' : '')

const removeRow = async (index, row) => {
  if (planRows.value.length <= 1) return
  if (row?.planId) {
    try {
      await ElMessageBox.confirm(
        `确认从项目中删除产品 ${row.product_model || ''}？`, '提示', { type: 'warning' })
    } catch { return }
  }
  planRows.value.splice(index, 1)
}

const onRowProductPicked = (row, product) => {
  if (!product) {
    row.productcategory = null
    row.product = null
    row.industry_attachment_name = ''
    row.industry_attachment_code = ''
    return
  }
  row.productcategory = product.productcategory
  row.product = product.id
  onRowProductChange(row)
}

const onRowProductChange = (row) => { loadPowerModelInfo(row) }

const rowProducts = (row) => (
  row.productcategory
    ? products.value.filter(p => p.productcategory === row.productcategory)
    : []
)

const rowsEmptyText = computed(() => {
  if (isProjectEdit.value) {
    return rowsLoading.value ? '正在读取项目产品...' : '项目暂无产品计划，请添加产品行'
  }
  if (form.source === 'reserve') return '请添加产品行'
  if (!form.contract) return '请选择项目，系统会自动带出该项目下的产品'
  return rowsLoading.value ? '正在读取合同产品...' : '该项目暂无合同产品'
})

const loadProjectOptions = async () => {
  try {
    const data = await request.get('/plan/project-options/', { silent: true })
    projectOptions.value = data.results || []
  } catch {
    projectOptions.value = []
  }
}

const loadContractProducts = async () => {
  resetRows()
  if (form.source !== 'contract' || !form.contract) return
  rowsLoading.value = true
  try {
    const data = await request.get('/plan/contract-products/', {
      params: { contract: form.contract }, silent: true,
    })
    applyProjectParameters(data.project_parameters)
    planRows.value = (data.results || []).map(item => newRow({
      productcategory: item.category_id,
      productcategory_name: item.category_name,
      product: item.product_id,
      product_model: item.product_model,
      quantity: item.quantity || 1,
      industry_attachment_name: item.industry_attachment_name || '',
      industry_attachment_code: item.industry_attachment_code || '',
      locked: true,
    }))
  } catch {
    ElMessage.error('合同产品读取失败，请重新选择项目')
  } finally {
    rowsLoading.value = false
  }
}

const onContractChange = () => {
  if (!isEdit.value && !isProjectEdit.value) loadContractProducts()
}

const checkReserveCode = async () => {
  const code = (form.reserve_code || '').trim().toUpperCase()
  reserveError.value = ''
  reserveHint.value = null
  if (!code) return
  try {
    const params = { code }
    // 编辑已有批次时排除自身，否则会判定自己撞自己
    if (form.reserve_batch) params.exclude = form.reserve_batch
    const data = await request.get('/plan/reserve-available/', { params })
    if (data.available) {
      reserveHint.value = { ok: true, text: '备用编号可用' }
    } else {
      reserveError.value = data.reason || '备用编号不可用'
      reserveHint.value = { ok: false, text: data.reason || '备用编号不可用' }
    }
  } catch {
    // 检测失败不阻断保存，后端保存时还会再校验一次
  }
}

const onReserveInput = () => {
  clearTimeout(reserveTimer)
  reserveError.value = ''
  reserveHint.value = null
  reserveTimer = setTimeout(checkReserveCode, 500)
}

// 切换来源时清掉另一侧的取值，避免同时带着合同与备用编号入库
watch(() => form.source, (source) => {
  if (source === 'contract') {
    form.reserve_code = ''
    form.reserve_batch = null
    reserveError.value = ''
    reserveHint.value = null
  } else {
    form.contract = null
  }
  if (!isEdit.value && !isProjectEdit.value) {
    resetRows()
    resetProjectParameters()
    if (source === 'reserve') addRow()
    else loadContractProducts()
  }
})

const ensureOption = async (storeKey, id) => {
  const arr = dictStore[storeKey]
  if (!id || arr.some(item => item.id === id)) return
  try {
    const item = await request.get(`/${storeKey.replace('s','')}/${id}/`)
    dictStore[storeKey].push(item)
  } catch {}
}

const ensureCategory = async (id) => {
  if (!id || dictStore.categories.some(item => item.id === id)) return
  try {
    const item = await request.get(`/productcategory/${id}/`)
    dictStore.categories.push(item)
  } catch {}
}

const loadProjectData = async () => {
  const params = {}
  if (route.query.contract) params.contract = route.query.contract
  else if (route.query.reserve_batch) params.reserve_batch = route.query.reserve_batch
  else if (route.query.reserve) params.reserve = route.query.reserve
  else {
    ElMessage.error('缺少项目参数')
    return
  }
  rowsLoading.value = true
  try {
    const data = await request.get('/plan/project-detail/', { params })
    const project = data.project || {}
    const plans = data.results || []
    await Promise.all([
      project.contract ? ensureOption('contracts', project.contract) : Promise.resolve(),
      ...plans.map(item => ensureOption('products', item.product)),
      ...plans.map(item => ensureCategory(item.productcategory)),
    ])
    const effectiveDate = data.effective_date || localToday()
    const deliveryDate = data.delivery_date || addDays(effectiveDate, 60)
    const existingLeadDays = daysBetween(effectiveDate, deliveryDate)
    Object.assign(form, {
      id: null,
      source: project.contract ? 'contract' : 'reserve',
      contract: project.contract || null,
      reserve_code: project.reserve_code || '',
      reserve_batch: project.reserve_batch || null,
      productcategory: null, product: null, quantity: 1, unit: 1, configuration: '',
      effective_date: effectiveDate,
      lead_days: existingLeadDays && existingLeadDays > 0 ? existingLeadDays : 60,
      delivery_date: deliveryDate,
      completed_status: 1, quantity_reason: '',
      industry_attachment_name: '', industry_attachment_code: '',
    })
    applyProjectParameters(data.project_parameters)
    planRows.value = plans.map(item => newRow({
      planId: item.id,
      productcategory: item.productcategory,
      productcategory_name: item.productcategory_name || '',
      product: item.product,
      product_model: item.product_model || '',
      quantity: item.quantity ?? 1,
      unit: item.unit ?? 1,
      configuration: item.configuration || '',
      industry_attachment_name: item.industry_attachment_name || '',
      industry_attachment_code: item.industry_attachment_code || '',
      originalQuantity: item.quantity ?? null,
      tasked_quantity: item.tasked_quantity ?? 0,
      delivered_quantity: item.delivered_quantity ?? 0,
      completed_status: item.completed_status ?? 1,
      locked: false,
    }))
    initialPlanIds.value = plans.map(item => item.id)
  } catch {
    ElMessage.error('项目生产计划读取失败')
  } finally {
    rowsLoading.value = false
  }
}

const loadData = async () => {
  try {
    await dictStore.fetchAll()
  } catch {}
  if (isProjectEdit.value) {
    await loadProjectData()
    return
  }
  if (!isEdit.value) {
    const today = localToday()
    Object.assign(form, {
      id: null, source: 'contract', contract: null, reserve_code: '', reserve_batch: null,
      productcategory: null, product: null, quantity: 1, unit: 1, configuration: '',
      effective_date: today, lead_days: 60, delivery_date: addDays(today, 60),
      completed_status: 1, quantity_reason: '',
      industry_attachment_name: '', industry_attachment_code: '',
    })
    resetRows()
    resetProjectParameters()
    if (form.source === 'reserve') addRow()
    await loadProjectOptions()
    const contractId = Number(route.query.contract) || null
    if (contractId) {
      if (!projectOptions.value.some(c => c.id === contractId)) {
        ElMessage.warning('该合同已生成生产计划或暂无可排产产品')
        return
      }
      form.contract = contractId
      await loadContractProducts()
    }
    return
  }
  try {
    const data = await request.get(`/plan/${route.params.id}/`)
    await Promise.all([
      ensureOption('products', data.product),
      data.contract ? ensureOption('contracts', data.contract) : Promise.resolve(),
    ])
    const effectiveDate = data.effective_date || ''
    const deliveryDate = data.delivery_date || ''
    const existingLeadDays = daysBetween(effectiveDate, deliveryDate)
    const leadDays = existingLeadDays && existingLeadDays > 0 ? existingLeadDays : 60
    Object.assign(form, {
      id: data.id,
      source: data.contract ? 'contract' : 'reserve',
      contract: data.contract || null,
      reserve_code: data.reserve_code || '',
      reserve_batch: data.reserve_batch || null,
      productcategory: data.productcategory || null, product: data.product || null,
      quantity: data.quantity ?? 1, unit: data.unit ?? 1, configuration: data.configuration || '',
      effective_date: effectiveDate, lead_days: leadDays,
      delivery_date: deliveryDate || addDays(effectiveDate, leadDays),
      completed_status: data.completed_status ?? 1, quantity_reason: '',
      industry_attachment_name: data.industry_attachment_name || '',
      industry_attachment_code: data.industry_attachment_code || '',
    })
    applyProjectParameters(data.project_parameters)
    if (!form.industry_attachment_name) loadPowerModelInfo(form)
    originalQuantity.value = data.quantity ?? null
    deliveredQuantity.value = data.delivered_quantity ?? 0
    taskedQuantity.value = data.tasked_quantity ?? 0
  } catch {}
}

const validateCables = () => {
  for (const [index, cable] of cables.value.entries()) {
    if (!cable.length || cable.length <= 0) {
      ElMessage.warning(`第 ${index + 1} 条线缆长度必须大于 0`)
      return false
    }
    if (!cable.count || cable.count < 1) {
      ElMessage.warning(`第 ${index + 1} 条线缆根数必须大于 0`)
      return false
    }
  }
  return true
}

const saveErrorText = (detail) => {
  const first = detail?.items && typeof detail.items === 'object'
    ? Object.values(detail.items)[0]
    : null
  const itemsError = typeof detail?.items === 'string' ? detail.items : null
  const project = detail?.project_parameters
  const firstCable = project?.cables
    ? (Array.isArray(project.cables) ? project.cables[0] : Object.values(project.cables)[0])
    : null
  return detail?.detail || itemsError || detail?.quantity_reason?.[0]
    || detail?.removed_ids?.[0] || first?.detail
    || first?.reserve_code_input?.[0] || first?.reserve_code?.[0]
    || first?.contract?.[0] || first?.product?.[0]
    || first?.productcategory?.[0] || first?.quantity?.[0]
    || first?.configuration?.[0] || first?.delivery_date?.[0]
    || firstCable?.length?.[0]
    || firstCable?.count?.[0]
    || '保存失败'
}

const handleSave = async () => {
  if (!canSave.value) {
    ElMessage.warning(form.source === 'contract' ? '请选择项目' : '请填写可用的备用编号')
    return
  }
  if (!validateCables()) return

  if (isProjectEdit.value) {
    if (!planRows.value.length) { ElMessage.warning('请至少保留一条产品计划'); return }
    for (const [index, row] of planRows.value.entries()) {
      if (!row.productcategory) { ElMessage.warning(`第 ${index + 1} 行请选择产品名称`); return }
      if (!row.product) { ElMessage.warning(`第 ${index + 1} 行请选择产品型号`); return }
      if (!row.quantity || row.quantity < 1) { ElMessage.warning(`第 ${index + 1} 行数量必须大于 0`); return }
      const floor = Math.max(row.tasked_quantity || 0, row.delivered_quantity || 0)
      if (floor > 0 && row.quantity < floor) {
        ElMessage.warning(`第 ${index + 1} 行数量不能小于已派单数量 ${row.tasked_quantity} / 已发货数量 ${row.delivered_quantity}`)
        return
      }
    }
    if (projectQuantityChanged.value && !form.quantity_reason.trim()) {
      ElMessage.warning('修改计划数量必须填写变更原因')
      return
    }
    const items = planRows.value.map(row => ({
      ...(row.planId ? { id: row.planId } : {}),
      productcategory: row.productcategory,
      product: row.product,
      quantity: row.quantity,
      unit: row.unit,
      configuration: row.configuration,
      industry_attachment_name: row.industry_attachment_name || '',
      industry_attachment_code: row.industry_attachment_code || '',
    }))
    const keptIds = new Set(planRows.value.filter(row => row.planId).map(row => row.planId))
    const removedIds = initialPlanIds.value.filter(id => !keptIds.has(id))
    saving.value = true
    try {
      const data = await request.post('/plan/project-bulk-update/', {
        contract: form.source === 'contract' ? form.contract : null,
        reserve_batch: form.source === 'reserve' ? form.reserve_batch : null,
        reserve: form.source === 'reserve' ? form.reserve_code : null,
        effective_date: form.effective_date,
        delivery_date: form.delivery_date,
        quantity_reason: form.quantity_reason,
        items,
        removed_ids: removedIds,
        project_parameters: projectParameterPayload(),
      })
      ElMessage.success(`保存成功，已更新 ${data.updated || 0} 条、新增 ${data.created || 0} 条生产计划`)
      router.push('/plan')
    } catch (e) {
      ElMessage.error(saveErrorText(e?.response?.data))
    } finally { saving.value = false }
    return
  }

  if (isEdit.value) {
    if (!form.productcategory) { ElMessage.warning('请选择产品名称'); return }
    if (!form.product) { ElMessage.warning('请选择产品型号'); return }
    if (quantityChanged.value && !form.quantity_reason.trim()) {
      ElMessage.warning('修改计划数量必须填写变更原因')
      return
    }
    const floor = Math.max(deliveredQuantity.value, taskedQuantity.value)
    if (floor > 0 && form.quantity < floor) {
      ElMessage.warning(`计划数量不能小于已派单数量 ${taskedQuantity.value} / 已发货数量 ${deliveredQuantity.value}`)
      return
    }
    saving.value = true
    try {
      const payload = {
        contract: form.source === 'contract' ? form.contract : null,
        reserve_batch: form.source === 'reserve' ? form.reserve_batch : null,
        productcategory: form.productcategory, product: form.product,
        quantity: form.quantity, unit: form.unit, configuration: form.configuration,
        effective_date: form.effective_date, delivery_date: form.delivery_date,
        quantity_reason: form.quantity_reason,
        project_parameters: projectParameterPayload(),
        industry_attachment_name: form.industry_attachment_name || '',
        industry_attachment_code: form.industry_attachment_code || '',
      }
      // 新编号还没有批次记录，交给后端按 reserve_code_input 建批次
      if (form.source === 'reserve' && !form.reserve_batch) {
        payload.reserve_code_input = form.reserve_code.trim().toUpperCase()
      }
      await request.put(`/plan/${form.id}/`, payload)
      ElMessage.success('保存成功')
      router.push('/plan')
    } catch (e) {
      ElMessage.error(saveErrorText(e?.response?.data))
    } finally { saving.value = false }
    return
  }

  if (!planRows.value.length) {
    ElMessage.warning(form.source === 'contract'
      ? '该项目暂无合同产品，无法生成生产计划'
      : '请至少添加一条产品行')
    return
  }
  for (const [index, row] of planRows.value.entries()) {
    if (!row.productcategory) {
      ElMessage.warning(`第 ${index + 1} 行请选择产品名称`)
      return
    }
    if (!row.product) {
      ElMessage.warning(`第 ${index + 1} 行请选择产品型号`)
      return
    }
    if (!row.quantity || row.quantity < 1) {
      ElMessage.warning(`第 ${index + 1} 行数量必须大于 0`)
      return
    }
  }

  const common = {
    contract: form.source === 'contract' ? form.contract : null,
    reserve_batch: form.source === 'reserve' ? form.reserve_batch : null,
    effective_date: form.effective_date,
    delivery_date: form.delivery_date,
  }
  // 新编号还没有批次记录，交给后端按 reserve_code_input 建批次
  if (form.source === 'reserve' && !form.reserve_batch) {
    common.reserve_code_input = form.reserve_code.trim().toUpperCase()
  }
  const items = planRows.value.map(row => ({
    ...common,
    productcategory: row.productcategory,
    product: row.product,
    quantity: row.quantity,
    unit: row.unit,
    configuration: row.configuration,
    industry_attachment_name: row.industry_attachment_name || '',
    industry_attachment_code: row.industry_attachment_code || '',
  }))

  saving.value = true
  try {
    await request.post('/plan/bulk-create/', {
      items,
      project_parameters: projectParameterPayload(),
    })
    ElMessage.success(`保存成功，已生成 ${items.length} 条生产计划`)
    router.push('/plan')
  } catch (e) {
    ElMessage.error(saveErrorText(e?.response?.data))
  } finally { saving.value = false }
}

const goBack = () => router.push('/plan')

onMounted(loadData)
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.footer-actions { margin-top: 20px; padding-top: 16px; border-top: 1px solid #e4e7ed; display: flex; justify-content: flex-end; gap: 8px; }
.reserve-hint { font-size: 12px; line-height: 1.6; margin-top: 2px; }
.reserve-hint.ok { color: #67c23a; }
.reserve-hint.bad { color: #f56c6c; }
.status-tip { font-size: 12px; color: #909399; margin-top: 2px; }
.rows-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.rows-tip { font-size: 12px; color: #909399; }
.product-rows { width: 100%; }
.product-rows :deep(.highlight-row td) { background: #fff7e6 !important; }
.readonly-cell { color: #303133; }
.rows-summary { margin-top: 8px; font-size: 12px; color: #909399; }
.muted-cell { color: #a8abb2; font-size: 12px; }
.attachment-readonly { min-height: 32px; display: flex; align-items: center; }
.project-param-tip { margin: -2px 0 10px; font-size: 12px; color: #909399; }
</style>
