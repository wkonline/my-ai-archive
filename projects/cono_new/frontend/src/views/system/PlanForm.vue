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
            <el-form-item label="合同编号" required>
              <el-select v-model="form.contract" filterable style="width:100%">
                <el-option v-for="c in contractOptions" :key="c.id" :label="c.contract_number" :value="c.id" />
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
            <el-form-item label="产品名称" required>
              <el-select v-model="form.productcategory" filterable style="width:100%" @change="onCategoryChange">
                <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="产品型号" required>
              <el-select v-model="form.product" filterable style="width:100%">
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
            <el-form-item label="生效日期">
              <el-date-picker v-model="form.effective_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="交货日期">
              <el-date-picker v-model="form.delivery_date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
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
        </el-row>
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
import { Calendar } from '@element-plus/icons-vue'
import request from '../../api/request'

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
})
const originalQuantity = ref(null)
const deliveredQuantity = ref(0)
const taskedQuantity = ref(0)
const reserveError = ref('')
const reserveHint = ref(null)
let reserveTimer = null

const dictStore = useDictStore()
const categories = computed(() => dictStore.categories)
const products = computed(() => dictStore.products)
const contractOptions = computed(() => dictStore.contracts)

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

const onCategoryChange = () => { form.product = null }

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
    })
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
    })
    originalQuantity.value = data.quantity ?? null
    deliveredQuantity.value = data.delivered_quantity ?? 0
    taskedQuantity.value = data.tasked_quantity ?? 0
  } catch {}
}

const handleSave = async () => {
  if (!canSave.value) {
    ElMessage.warning(form.source === 'contract' ? '请选择合同编号' : '请填写可用的备用编号')
    return
  }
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
    }
    // 新编号还没有批次记录，交给后端按 reserve_code_input 建批次
    if (form.source === 'reserve' && !form.reserve_batch) {
      payload.reserve_code_input = form.reserve_code.trim().toUpperCase()
    }
    if (form.id) await request.put(`/plan/${form.id}/`, payload)
    else await request.post('/plan/', payload)
    ElMessage.success('保存成功')
    router.push('/plan')
  } catch (e) {
    const detail = e?.response?.data
    ElMessage.error(detail?.detail || detail?.reserve_code_input?.[0]
      || detail?.reserve_code?.[0] || detail?.contract?.[0] || detail?.quantity?.[0] || '保存失败')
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
</style>
