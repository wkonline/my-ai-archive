<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑铭牌' : '新增铭牌' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" ref="formRef" label-width="140px">
        <el-divider content-position="left"><el-icon><PriceTag /></el-icon> 铭牌库选择</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="产品名称" required>
              <ProductPicker
                v-model:category="form.productcategory"
                v-model:product="form.product"
                @selected="onProductPicked"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="产品型号" required>
              <el-select v-model="form.product" filterable :disabled="!form.productcategory" style="width:100%" @change="onProductChange">
                <el-option v-for="p in filteredProducts" :key="p.id" :label="p.model" :value="p.id">
                  <span>{{ p.model }}</span>
                  <span v-if="p.label_id" class="label-tag">已有铭牌</span>
                </el-option>
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-alert v-if="lookupState === 'found'" title="已加载该产品型号的铭牌参数，可直接修改后保存" type="success" :closable="false" show-icon class="lookup-alert" />
        <el-alert v-else-if="lookupState === 'new'" title="该产品型号还没有铭牌，请填写参数后保存" type="info" :closable="false" show-icon class="lookup-alert" />

        <el-divider content-position="left"><el-icon><PriceTag /></el-icon> 铭牌参数内容</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="电源功率(kW)"><el-input v-model="form.power" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="电源频率(kHz)"><el-input v-model="form.frequency" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="供电容量(kVA)"><el-input v-model="form.sup_capacity" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="供电电压(V)"><el-input v-model="form.sup_voltage" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="供电频率(Hz)"><el-input v-model="form.sup_frequency" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="供电电流(A)"><el-input v-model="form.sup_current" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最高进水温度(°C)"><el-input v-model="form.max_in_temp" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最大压力(MPa)"><el-input v-model="form.max_pressure" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最小流量(L/min)"><el-input v-model="form.min_flow" /></el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="最小压力(MPa)"><el-input v-model="form.min_pressure" /></el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <div class="footer-actions">
        <el-button @click="goBack">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { PriceTag } from '@element-plus/icons-vue'
import request from '../../api/request'
import ProductPicker from '../../components/ProductPicker.vue'

const LABEL_FIELDS = [
  'power', 'frequency', 'sup_capacity', 'sup_voltage', 'sup_frequency',
  'sup_current', 'max_in_temp', 'max_pressure', 'min_flow', 'min_pressure',
]

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const saving = ref(false)
const formRef = ref()
const form = reactive({
  id: null, productcategory: null, product: null,
  power: '', frequency: '', sup_capacity: '', sup_voltage: '',
  sup_frequency: '', sup_current: '', max_in_temp: '', max_pressure: '',
  min_flow: '', min_pressure: '',
})
const products = ref([])
const lookupState = ref('')

const filteredProducts = computed(() => products.value.filter(
  p => p.productcategory === form.productcategory))

const assignLabel = (data) => {
  form.id = data.id || null
  for (const field of LABEL_FIELDS) form[field] = data[field] || ''
}

const clearLabel = () => {
  form.id = null
  for (const field of LABEL_FIELDS) form[field] = ''
}

const loadOptions = async () => {
  try {
    const data = await request.get('/product-label/options/', { silent: true })
    products.value = data.products || []
  } catch { /* 选项加载失败时保留空列表 */ }
}

const loadLabel = async (productId) => {
  if (!productId) {
    clearLabel()
    lookupState.value = ''
    return
  }
  try {
    const data = await request.get('/product-label/lookup/', {
      params: { product: productId }, silent: true,
    })
    if (data?.id) {
      assignLabel(data)
      lookupState.value = 'found'
    } else {
      clearLabel()
      lookupState.value = 'new'
    }
  } catch {
    clearLabel()
    lookupState.value = ''
  }
}

const onProductPicked = (product) => {
  if (!product) {
    form.productcategory = null
    form.product = null
    clearLabel()
    lookupState.value = ''
    return
  }
  form.productcategory = product.productcategory
  form.product = product.id
  loadLabel(product.id)
}

const onProductChange = (productId) => {
  loadLabel(productId)
}

const loadData = async () => {
  await loadOptions()
  if (!isEdit.value) return
  try {
    const data = await request.get(`/product-label/${route.params.id}/`)
    assignLabel(data)
    form.product = data.product || null
    const product = products.value.find(p => p.id === form.product)
    form.productcategory = product?.productcategory || null
    lookupState.value = 'found'
  } catch {}
}

const handleSave = async () => {
  if (!form.productcategory) { ElMessage.warning('请选择产品名称'); return }
  if (!form.product) { ElMessage.warning('请选择产品型号'); return }
  saving.value = true
  try {
    const payload = { product: form.product }
    for (const field of LABEL_FIELDS) payload[field] = form[field]
    if (form.id) await request.put(`/product-label/${form.id}/`, payload)
    else await request.post('/product-label/', payload)
    ElMessage.success('保存成功')
    router.push('/product-label')
  } finally { saving.value = false }
}

const goBack = () => router.push('/product-label')

onMounted(loadData)
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.lookup-alert { margin-bottom: 14px; }
.label-tag { float: right; color: #67c23a; font-size: 12px; }
.footer-actions { margin-top: 20px; padding-top: 16px; border-top: 1px solid #e4e7ed; display: flex; justify-content: flex-end; gap: 8px; }
</style>
