<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑生产计划' : '新增生产计划' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" ref="formRef" label-width="110px">
        <el-divider content-position="left"><el-icon><Calendar /></el-icon> 生产计划信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="24">
            <el-form-item label="计划来源">
              <el-radio-group v-model="form.source" :disabled="isEdit && !!form.contract">
                <el-radio-button value="contract">正式合同</el-radio-button>
                <el-radio-button value="reserve">备用编号（暂无合同）</el-radio-button>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col v-if="form.source === 'contract'" :span="12">
            <el-form-item :label="isEdit ? '合同编号' : '项目'" required>
              <el-select
                v-model="form.contract"
                filterable
                placeholder="请选择项目"
                style="width:100%"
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
                        :disabled="isEdit && !!form.reserve_batch" @input="onReserveInput" />
              <div v-if="reserveHint" class="reserve-hint" :class="reserveHint.ok ? 'ok' : 'bad'">
                {{ reserveHint.text }}
              </div>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="生效日期">
              <el-date-picker v-model="form.effective_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="交货日期">
              <el-date-picker v-model="form.delivery_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>

          <template v-if="isEdit">
            <el-col :span="12">
              <el-form-item label="产品名称" required>
                <el-select v-model="form.productcategory" filterable style="width:100%" @change="onCategoryChange">
                  <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
                </el-select>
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
              <el-form-item label="详细配置">
                <el-input v-model="form.configuration" type="textarea" :rows="3" placeholder="请输入详细配置信息" />
              </el-form-item>
            </el-col>
          </template>
        </el-row>

        <template v-if="!isEdit">
          <el-divider content-position="left"><el-icon><Box /></el-icon> 产品明细</el-divider>
          <div class="rows-head">
            <span class="rows-tip">
              {{ form.source === 'contract'
                ? '选择项目后自动带出合同产品，可逐项调整数量、单位和详细配置。'
                : '备用编号没有合同产品，请手动添加产品行。' }}
            </span>
            <el-button
              v-if="form.source === 'reserve'"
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
            class="product-rows"
          >
            <el-table-column label="产品名称" min-width="170">
              <template #default="{ row }">
                <span v-if="row.locked" class="readonly-cell">{{ row.productcategory_name || '—' }}</span>
                <el-select
                  v-else
                  v-model="row.productcategory"
                  filterable
                  placeholder="请选择产品名称"
                  style="width:100%"
                  @change="onRowCategoryChange(row)"
                >
                  <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
                </el-select>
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
              <template #default>
                <el-tag size="small" type="info" effect="plain">待排产</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="详细配置" min-width="220">
              <template #default="{ row }">
                <el-input
                  v-model="row.configuration"
                  type="textarea"
                  :rows="2"
                  placeholder="填写详细配置要求"
                />
              </template>
            </el-table-column>
            <el-table-column label="项目参数" width="96" align="center">
              <template #default="{ row }">
                <el-tag size="small" :type="hasRowParams(row) ? 'success' : 'info'" effect="plain">
                  {{ hasRowParams(row) ? '已配置' : '待配置' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              v-if="form.source === 'reserve'"
              label="操作"
              width="76"
              align="center"
            >
              <template #default="{ $index }">
                <el-button
                  class="op-btn op-delete"
                  size="small"
                  :disabled="planRows.length <= 1"
                  @click="removeRow($index)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="planRows.length" class="rows-summary">
            共 {{ planRows.length }} 项产品，保存后将生成 {{ planRows.length }} 条生产计划。
          </div>
        </template>

        <el-divider content-position="left"><el-icon><Setting /></el-icon> 项目参数</el-divider>
        <el-tabs
          v-if="parameterTargets.length"
          v-model="activeParamKey"
          :type="isEdit ? '' : 'border-card'"
          class="param-tabs"
        >
          <el-tab-pane
            v-for="target in parameterTargets"
            :key="target.key"
            :name="target.key"
            :label="target.label"
          >
            <PlanParameterPanel :params="target.params" :model-code="target.modelCode" />
          </el-tab-pane>
        </el-tabs>
        <div v-else class="param-empty">
          选择项目或添加产品行后，可配置柜体颜色、安装方向和线缆参数。
        </div>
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
import { ElMessage } from 'element-plus'
import { useDictStore } from '../../stores/dictCache'
import { Box, Calendar, Delete, Plus, Setting } from '@element-plus/icons-vue'
import request from '../../api/request'
import PlanParameterPanel from './PlanParameterPanel.vue'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const saving = ref(false)
const formRef = ref()
const form = reactive({
  id: null, source: 'contract', contract: null,
  reserve_code: '', reserve_batch: null,
  productcategory: null, product: null,
  quantity: 1, unit: 1, configuration: '', effective_date: '', delivery_date: '',
  completed_status: 1, quantity_reason: '',
  cabinet_color: '', air_condition_direction: '', water_port_direction: '',
  load_wire_count: null, load_wire_length: null,
  communication_wire_count: null, communication_wire_length: null,
  industry_attachment_name: '', industry_attachment_code: '',
})
const originalQuantity = ref(null)
const deliveredQuantity = ref(0)
const taskedQuantity = ref(0)
const reserveError = ref('')
const reserveHint = ref(null)
let reserveTimer = null
const planRows = ref([])
const rowsLoading = ref(false)
const activeParamKey = ref('')
let rowSeq = 0

const dictStore = useDictStore()
const categories = computed(() => dictStore.categories)
const products = computed(() => dictStore.products)
const projectOptions = ref([])
const contractOptions = computed(() => (
  isEdit.value ? dictStore.contracts : projectOptions.value
))

const filteredProducts = computed(() => {
  if (!form.productcategory) return products.value
  return products.value.filter(p => p.productcategory === form.productcategory)
})

const STATUS_TEXT = { 1: '待排产', 2: '生产中', 4: '部分完成', 3: '已完成' }
const statusText = computed(() => STATUS_TEXT[form.completed_status] || '待排产')

// 计划量一旦改动就必须填原因，否则等于绕过状态推导手改状态
const quantityChanged = computed(
  () => isEdit.value && originalQuantity.value !== null && form.quantity !== originalQuantity.value)

const canSave = computed(() => {
  if (form.source === 'contract') return !!form.contract
  return !!form.reserve_code && !reserveError.value
})

const onCategoryChange = () => {
  form.product = null
  form.industry_attachment_name = ''
  form.industry_attachment_code = ''
}

const onProductChange = () => { loadPowerModelInfo(form) }

const contractLabel = (contract) => (
  contract.customer_name
    ? `${contract.contract_number} · ${contract.customer_name}`
    : contract.contract_number
)

const newRow = (overrides = {}) => ({
  key: ++rowSeq,
  productcategory: null,
  productcategory_name: '',
  product: null,
  product_model: '',
  quantity: 1,
  unit: 1,
  configuration: '',
  cabinet_color: '',
  air_condition_direction: '',
  water_port_direction: '',
  load_wire_count: null,
  load_wire_length: null,
  communication_wire_count: null,
  communication_wire_length: null,
  industry_attachment_name: '',
  industry_attachment_code: '',
  locked: false,
  ...overrides,
})

const rowModel = (row) => (
  row.product_model || products.value.find(p => p.id === row.product)?.model || ''
)

const parameterTargets = computed(() => {
  if (isEdit.value) {
    return [{
      key: 'edit',
      label: `当前产品${rowModel(form) ? ' · ' + rowModel(form) : ''}`,
      modelCode: rowModel(form),
      params: form,
    }]
  }
  return planRows.value.map((row, index) => ({
    key: String(row.key),
    label: `产品 ${index + 1}${rowModel(row) ? ' · ' + rowModel(row) : ''}`,
    modelCode: rowModel(row),
    params: row,
  }))
})

watch(parameterTargets, (targets) => {
  if (!targets.some(target => target.key === activeParamKey.value)) {
    activeParamKey.value = targets[0]?.key || ''
  }
}, { immediate: true })

const hasRowParams = (row) => Boolean(
  row.cabinet_color
  || row.air_condition_direction
  || row.water_port_direction
  || row.load_wire_count
  || row.load_wire_length
  || row.communication_wire_count
  || row.communication_wire_length
  || row.industry_attachment_name
)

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

const removeRow = (index) => {
  if (planRows.value.length > 1) planRows.value.splice(index, 1)
}

const onRowCategoryChange = (row) => {
  row.product = null
  row.industry_attachment_name = ''
  row.industry_attachment_code = ''
}

const onRowProductChange = (row) => { loadPowerModelInfo(row) }

const rowProducts = (row) => (
  row.productcategory
    ? products.value.filter(p => p.productcategory === row.productcategory)
    : []
)

const rowsEmptyText = computed(() => {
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
  if (!isEdit.value) loadContractProducts()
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
  if (!isEdit.value) {
    resetRows()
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

const loadData = async () => {
  try {
    await dictStore.fetchAll()
  } catch {}
  if (!isEdit.value) {
    Object.assign(form, {
      id: null, source: 'contract', contract: null, reserve_code: '', reserve_batch: null,
      productcategory: null, product: null, quantity: 1, unit: 1, configuration: '',
      effective_date: new Date().toISOString().slice(0, 10), delivery_date: '',
      completed_status: 1, quantity_reason: '',
      cabinet_color: '', air_condition_direction: '', water_port_direction: '',
      load_wire_count: null, load_wire_length: null,
      communication_wire_count: null, communication_wire_length: null,
      industry_attachment_name: '', industry_attachment_code: '',
    })
    resetRows()
    if (form.source === 'reserve') addRow()
    await loadProjectOptions()
    return
  }
  try {
    const data = await request.get(`/plan/${route.params.id}/`)
    await Promise.all([
      ensureOption('products', data.product),
      data.contract ? ensureOption('contracts', data.contract) : Promise.resolve(),
    ])
    Object.assign(form, {
      id: data.id,
      source: data.contract ? 'contract' : 'reserve',
      contract: data.contract || null,
      reserve_code: data.reserve_code || '',
      reserve_batch: data.reserve_batch || null,
      productcategory: data.productcategory || null, product: data.product || null,
      quantity: data.quantity ?? 1, unit: data.unit ?? 1, configuration: data.configuration || '',
      effective_date: data.effective_date || '', delivery_date: data.delivery_date || '',
      completed_status: data.completed_status ?? 1, quantity_reason: '',
      cabinet_color: data.cabinet_color || '',
      air_condition_direction: data.air_condition_direction || '',
      water_port_direction: data.water_port_direction || '',
      load_wire_count: data.load_wire_count ?? null,
      load_wire_length: data.load_wire_length == null ? null : Number(data.load_wire_length),
      communication_wire_count: data.communication_wire_count ?? null,
      communication_wire_length: data.communication_wire_length == null
        ? null : Number(data.communication_wire_length),
      industry_attachment_name: data.industry_attachment_name || '',
      industry_attachment_code: data.industry_attachment_code || '',
    })
    if (!form.industry_attachment_name) loadPowerModelInfo(form)
    originalQuantity.value = data.quantity ?? null
    deliveredQuantity.value = data.delivered_quantity ?? 0
    taskedQuantity.value = data.tasked_quantity ?? 0
  } catch {}
}

const saveErrorText = (detail) => {
  const first = detail?.items && typeof detail.items === 'object'
    ? Object.values(detail.items)[0]
    : null
  return detail?.detail || first?.detail
    || first?.reserve_code_input?.[0] || first?.reserve_code?.[0]
    || first?.contract?.[0] || first?.product?.[0]
    || first?.productcategory?.[0] || first?.quantity?.[0]
    || first?.configuration?.[0] || first?.delivery_date?.[0]
    || '保存失败'
}

const handleSave = async () => {
  if (!canSave.value) {
    ElMessage.warning(form.source === 'contract' ? '请选择项目' : '请填写可用的备用编号')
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
        cabinet_color: form.cabinet_color || '',
        air_condition_direction: form.air_condition_direction || '',
        water_port_direction: form.water_port_direction || '',
        load_wire_count: form.load_wire_count ?? null,
        load_wire_length: form.load_wire_length ?? null,
        communication_wire_count: form.communication_wire_count ?? null,
        communication_wire_length: form.communication_wire_length ?? null,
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
    cabinet_color: row.cabinet_color || '',
    air_condition_direction: row.air_condition_direction || '',
    water_port_direction: row.water_port_direction || '',
    load_wire_count: row.load_wire_count ?? null,
    load_wire_length: row.load_wire_length ?? null,
    communication_wire_count: row.communication_wire_count ?? null,
    communication_wire_length: row.communication_wire_length ?? null,
    industry_attachment_name: row.industry_attachment_name || '',
    industry_attachment_code: row.industry_attachment_code || '',
  }))

  saving.value = true
  try {
    await request.post('/plan/bulk-create/', { items })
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
.readonly-cell { color: #303133; }
.rows-summary { margin-top: 8px; font-size: 12px; color: #909399; }
.param-tabs { margin-top: 2px; }
.param-tabs :deep(.el-tabs__header) { margin-bottom: 12px; }
.param-empty {
  padding: 18px;
  border: 1px dashed #d6e4f0;
  border-radius: 8px;
  color: #909399;
  font-size: 13px;
  text-align: center;
  background: #fbfdff;
}
</style>
