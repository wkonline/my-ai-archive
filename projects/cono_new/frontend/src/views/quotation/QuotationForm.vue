<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑产品报价单' : '新增产品报价单' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="100px">
        <el-divider content-position="left"><el-icon><CreditCard /></el-icon> 基础信息</el-divider>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="8">
            <el-form-item label="日期" prop="date">
              <el-date-picker
                v-model="form.date"
                type="date"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width:100%"
              />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12" :md="10">
            <el-form-item label="客户名称" prop="customer">
              <el-select
                v-model="form.customer"
                filterable
                remote
                :remote-method="searchCustomers"
                :loading="customerLoading"
                placeholder="输入客户名称搜索"
                style="width:100%"
                no-data-text="未找到匹配客户"
              >
                <el-option
                  v-for="customer in customers"
                  :key="customer.id"
                  :label="customer.company_name"
                  :value="customer.id"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>

        <el-divider content-position="left"><el-icon><List /></el-icon> 产品明细</el-divider>

        <div class="product-toolbar">
          <span class="product-hint">服务类型会显示在报价单的备注列，金额按数量 × 单价自动计算</span>
          <el-button type="primary" size="small" @click="addProductRow">
            <el-icon><Plus /></el-icon>添加明细行
          </el-button>
        </div>

        <el-table
          :data="productRows"
          border
          size="small"
          class="product-table"
          empty-text="请点击「添加明细行」增加产品明细"
        >
          <el-table-column label="序号" width="60" align="center">
            <template #default="{ $index }">{{ $index + 1 }}</template>
          </el-table-column>
          <el-table-column label="产品名称" min-width="220">
            <template #default="{ row }">
              <ProductPicker
                v-model:category="row.productcategory"
                v-model:product="row.product"
                placeholder="输入产品名称或型号"
                @selected="onProductPicked(row, $event)"
              />
            </template>
          </el-table-column>
          <el-table-column label="产品型号" min-width="150">
            <template #default="{ row }">
              <el-select v-model="row.product" placeholder="请选择" filterable :disabled="!row.productcategory" @change="syncRowUnit(row)">
                <el-option v-for="product in productsByCategory(row.productcategory)" :key="product.id" :label="product.model" :value="product.id" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="服务类型" width="120">
            <template #default="{ row }">
              <el-select v-model="row.service_type">
                <el-option label="销售服务" value="sale" />
                <el-option label="维修服务" value="repair" />
              </el-select>
            </template>
          </el-table-column>
          <el-table-column label="数量" width="90">
            <template #default="{ row }">
              <el-input-number v-model="row.quantity" :min="1" :controls="false" style="width:100%" @change="recalcRow(row)" />
            </template>
          </el-table-column>
          <el-table-column label="单位" width="70" align="center">
            <template #default="{ row }">{{ unitForRow(row) }}</template>
          </el-table-column>
          <el-table-column label="单价" width="120">
            <template #default="{ row }">
              <el-input-number v-model="row.unit_price" :min="0" :precision="2" :controls="false" style="width:100%" @change="recalcRow(row)" />
            </template>
          </el-table-column>
          <el-table-column label="金额" width="130" align="right">
            <template #default="{ row }">
              <span class="amount-cell">¥{{ money(row.amount) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="备注" min-width="150">
            <template #default="{ row }">
              <el-input v-model="row.remark" placeholder="选填" />
            </template>
          </el-table-column>
          <el-table-column label="操作" width="70" align="center" :show-overflow-tooltip="false">
            <template #default="{ $index }">
              <el-button type="danger" link size="small" @click="removeProductRow($index)">
                <el-icon><Delete /></el-icon>
              </el-button>
            </template>
          </el-table-column>
        </el-table>

        <div class="summary-strip">
          <span>已添加 <strong>{{ productRows.length }}</strong> 行明细</span>
          <span>产品总数量 <strong>{{ summaryQuantity }}</strong></span>
          <span class="summary-amount">报价金额合计 <strong>¥{{ money(summaryAmount) }}</strong></span>
        </div>
      </el-form>

      <div class="footer-actions">
        <el-button @click="goBack">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存报价单</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { CreditCard, List, Plus, Delete } from '@element-plus/icons-vue'
import request from '../../api/request'
import { applySearchResults } from '../../utils/dropdownOptions'
import ProductPicker from '../../components/ProductPicker.vue'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const saving = ref(false)
const formRef = ref()
const form = reactive({
  id: null,
  date: new Date().toISOString().slice(0, 10),
  customer: null,
})
const rules = {
  date: [{ required: true, message: '请选择日期', trigger: 'change' }],
  customer: [{ required: true, message: '请选择客户', trigger: 'change' }],
}

const customers = ref([])
const customerLoading = ref(false)
const categoryProducts = ref({})
const productRows = ref([])

const money = (value) => Number(value || 0).toLocaleString('zh-CN', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

const emptyProductRow = () => ({
  id: null,
  productcategory: null,
  product: null,
  unit: '',
  service_type: 'sale',
  quantity: 1,
  unit_price: 0,
  amount: 0,
  remark: '',
})

const summaryQuantity = computed(() =>
  productRows.value.reduce((sum, row) => sum + (Number(row.quantity) || 0), 0)
)
const summaryAmount = computed(() =>
  productRows.value.reduce((sum, row) => sum + (Number(row.amount) || 0), 0)
)

const productsByCategory = (categoryId) => {
  if (!categoryId) return []
  return categoryProducts.value[categoryId] || []
}

const unitForRow = (row) => {
  const product = productsByCategory(row.productcategory).find(item => item.id === row.product)
  return product?.unit || row.unit || ''
}

const syncRowUnit = (row) => {
  row.unit = unitForRow(row)
}

const recalcRow = (row) => {
  const quantity = Number(row.quantity) || 0
  const unitPrice = Number(row.unit_price) || 0
  row.amount = Math.round(quantity * unitPrice * 100) / 100
}

const addProductRow = () => {
  productRows.value.push(emptyProductRow())
}

const removeProductRow = (index) => {
  if (productRows.value.length > 1) {
    productRows.value.splice(index, 1)
  } else {
    Object.assign(productRows.value[0], emptyProductRow())
  }
}

const onProductPicked = (row, product) => {
  if (!product) {
    row.productcategory = null
    row.product = null
    return
  }
  row.productcategory = product.productcategory
  row.product = product.id
  row.unit = product.unit || ''
  loadProductsByCategory(product.productcategory)
}

const loadProductsByCategory = async (categoryId) => {
  if (!categoryId || categoryProducts.value[categoryId]) return
  try {
    const data = await request.get('/product/', {
      params: { productcategory: categoryId, page_size: 200 },
      silent: true,
    })
    categoryProducts.value[categoryId] = data.results || data || []
  } catch {
    categoryProducts.value[categoryId] = []
  }
}

const searchCustomers = async (keyword = '') => {
  customerLoading.value = true
  try {
    const data = await request.get('/customer/', {
      params: { keyword, page_size: 200 },
      silent: true,
    })
    customers.value = applySearchResults(
      data.results || data,
      form.customer,
      customers.value,
    )
  } catch {
    // 搜索失败时保留已选客户，避免下拉只显示 id
  } finally {
    customerLoading.value = false
  }
}

const ensureCustomerOption = async (customerId) => {
  if (!customerId || customers.value.some(customer => customer.id === customerId)) return
  try {
    const customer = await request.get(`/customer/${customerId}/`)
    if (customer?.id) customers.value = [customer, ...customers.value]
  } catch {}
}

const consumeQuotationPrefill = () => {
  const raw = sessionStorage.getItem('quotation_prefill')
  if (!raw) return null
  sessionStorage.removeItem('quotation_prefill')
  try {
    const data = JSON.parse(raw)
    if (!data || !data.customer || !Array.isArray(data.items)) return null
    return data
  } catch {
    return null
  }
}

const loadData = async () => {
  await searchCustomers('')

  if (!isEdit.value) {
    const prefill = consumeQuotationPrefill()
    if (prefill) {
      Object.assign(form, {
        date: prefill.date || form.date,
        customer: prefill.customer,
      })
      await ensureCustomerOption(prefill.customer)
      const items = prefill.items.map(item => ({
        ...emptyProductRow(),
        productcategory: item.productcategory,
        product: item.product,
        unit: item.unit || '',
        service_type: item.service_type || 'repair',
        quantity: Number(item.quantity) || 1,
        unit_price: Number(item.unit_price) || 0,
        amount: Number(item.amount) || 0,
        remark: item.remark || '',
      }))
      productRows.value = items.length ? items : [emptyProductRow()]
      items.forEach(item => loadProductsByCategory(item.productcategory))
    } else {
      productRows.value = [emptyProductRow()]
    }
    return
  }

  try {
    const row = await request.get(`/quotation/${route.params.id}/`)
    Object.assign(form, {
      id: row.id,
      date: row.date,
      customer: row.customer,
    })
    await ensureCustomerOption(row.customer)
    const items = (row.items || []).map(item => ({
      id: item.id,
      productcategory: item.productcategory,
      product: item.product,
      unit: item.unit || '',
      service_type: item.service_type || 'sale',
      quantity: Number(item.quantity) || 1,
      unit_price: Number(item.unit_price) || 0,
      amount: Number(item.amount) || 0,
      remark: item.remark || '',
    }))
    productRows.value = items.length ? items : [emptyProductRow()]
    items.forEach(item => loadProductsByCategory(item.productcategory))
  } catch {
    productRows.value = [emptyProductRow()]
  }
}

const handleSave = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    const validRows = productRows.value.filter(row => row.productcategory && row.product)
    if (!validRows.length) {
      ElMessage.warning('请至少添加一条有效的产品明细')
      return
    }
    const total = validRows.reduce((sum, row) => {
      const quantity = Number(row.quantity) || 0
      const unitPrice = Number(row.unit_price) || 0
      return sum + Math.round(quantity * unitPrice * 100) / 100
    }, 0)
    if (total <= 0) {
      ElMessage.warning('报价金额不能为 0，请填写产品单价')
      return
    }

    saving.value = true
    try {
      const payload = {
        date: form.date,
        customer: form.customer,
        items: validRows.map(row => ({
          productcategory: row.productcategory,
          product: row.product,
          service_type: row.service_type || 'sale',
          quantity: Number(row.quantity) || 0,
          unit_price: Number(row.unit_price) || 0,
          remark: row.remark || '',
        })),
      }
      if (form.id) {
        await request.put(`/quotation/${form.id}/`, payload)
        ElMessage.success('更新成功')
      } else {
        await request.post('/quotation/', payload)
        ElMessage.success('新增成功')
      }
      router.push('/quotation')
    } finally {
      saving.value = false
    }
  })
}

const goBack = () => router.push('/quotation')

onMounted(loadData)
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.product-toolbar {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 10px;
}
.product-hint { font-size: 12px; color: #909399; }
.product-table { width: 100%; }
.product-table :deep(.el-select) { width: 100%; }
.product-table :deep(.el-input-number) { width: 100%; }
.amount-cell { font-weight: 600; color: #0078e0; }
.summary-strip {
  display: flex; align-items: center; justify-content: flex-end; gap: 24px;
  margin-top: 12px; padding: 10px 14px;
  border: 1px solid #e4e7ed; border-radius: 6px; background: #f4f6f9;
  font-size: 13px; color: #606266;
}
.summary-strip strong { color: #0078e0; font-size: 14px; }
.summary-amount strong { color: #f56c6c; font-size: 16px; }
.footer-actions {
  margin-top: 20px; padding-top: 16px;
  border-top: 1px solid #e4e7ed;
  display: flex; justify-content: flex-end; gap: 8px;
}
</style>
