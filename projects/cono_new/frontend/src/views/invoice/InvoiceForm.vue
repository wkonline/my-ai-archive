<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑发票' : '新增发票' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" ref="formRef" label-width="110px">
        <el-divider content-position="left"><el-icon><Ticket /></el-icon> 发票信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="客户名称" required>
              <el-select v-model="form.customer" filterable remote :remote-method="searchCustomers" placeholder="请输入客户名称" style="width:100%" @change="onCustomerChange">
                <el-option v-for="c in customerOptions" :key="c.id" :label="c.company_name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="合同编号" required>
              <el-select v-model="form.contract" filterable :disabled="!form.customer" placeholder="选择待开票合同" style="width:100%" @change="onContractChange">
                <el-option v-for="c in contractOptions" :key="c.id" :label="contractLabel(c)" :value="c.id">
                  <span>{{ c.contract_number }}</span>
                  <span class="option-balance">余额 ¥{{ money(c.invoice_balance) }}</span>
                </el-option>
              </el-select>
              <div v-if="selectedContract" class="contract-meta">
                <span>发票余额：<strong>¥{{ money(selectedContract.invoice_balance) }}</strong></span>
                <el-link v-if="selectedContract.attachment" type="primary" :underline="false"
                  @click="openContractFile(selectedContract)">查看文件</el-link>
              </div>
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="开票日期" required>
              <el-date-picker v-model="form.date" type="date" value-format="YYYY-MM-DD" style="width:100%" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :span="8">
            <el-form-item label="发票金额" required>
              <el-input-number v-model="form.amount" :min="0" :precision="2" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="发票号" required>
              <el-input v-model="form.invoice_number" placeholder="如：INV-2024-001" style="width:100%" />
            </el-form-item>
          </el-col>
          <el-col :span="8" v-if="isEdit">
            <el-form-item label="开票人">
              <el-input :model-value="form.invoice_man_name || '-'" disabled />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <div class="footer-actions">
        <el-button @click="goBack">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存发票</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Ticket } from '@element-plus/icons-vue'
import request from '../../api/request'
import { applySearchResults, mergeSelectedOption } from '../../utils/dropdownOptions'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const saving = ref(false)
const formRef = ref()

// 新增发票时开票日期默认当天
const today = () => {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

const form = reactive({
  id: null, customer: null, contract: null, date: today(), amount: 0,
  invoice_number: '', invoice_man_name: ''
})

const customerOptions = ref([])
const contractOptions = ref([])
const initialContractId = ref(null)

const selectedContract = computed(() =>
  contractOptions.value.find(c => c.id === form.contract) || null)

const money = (value) => Number(value || 0).toLocaleString('zh-CN', {
  minimumFractionDigits: 2, maximumFractionDigits: 2,
})
const contractLabel = (c) => `${c.contract_number}（发票余额 ¥${money(c.invoice_balance)}）`

const searchCustomers = async (q) => {
  try {
    const data = await request.get('/invoice/customers/', { params: { q: q || '' } })
    customerOptions.value = applySearchResults(data, form.customer, customerOptions.value)
  } catch {}
}

const loadContractOptions = async (customerId, keep = null) => {
  if (!customerId) {
    contractOptions.value = []
    return
  }
  try {
    const data = await request.get('/invoice/contracts/', {
      params: { customer_id: customerId },
    })
    contractOptions.value = data || []
  } catch {
    contractOptions.value = []
  }
  if (keep && !contractOptions.value.some(c => c.id === keep.id)) {
    contractOptions.value.unshift(keep)
  }
}

const onCustomerChange = async (cid) => {
  form.contract = null
  form.amount = 0
  initialContractId.value = null
  await loadContractOptions(cid)
}

const onContractChange = (id) => {
  const contract = contractOptions.value.find(c => c.id === id)
  if (!contract) return
  // 编辑时保留原发票金额；只有改选其他合同时才按新合同的待开余额填充。
  if (isEdit.value && id === initialContractId.value) return
  form.amount = Number(contract.invoice_balance || 0)
}

const openContractFile = (contract) => {
  if (!contract?.attachment) return
  const raw = String(contract.attachment)
  const url = /^https?:\/\//i.test(raw)
    ? raw
    : `/media/${raw.replace(/^\/+/, '')}`
  window.open(url, '_blank')
}

const loadData = async () => {
  if (!isEdit.value) {
    Object.assign(form, { id: null, customer: null, contract: null, date: today(), amount: 0, invoice_number: '', invoice_man_name: '' })
    initialContractId.value = null
    await searchCustomers('')
    return
  }
  try {
    const data = await request.get(`/invoice/${route.params.id}/`)
    Object.assign(form, {
      id: data.id,
      customer: data.customer,
      contract: data.contract,
      date: data.date,
      amount: Number(data.amount),
      invoice_number: data.invoice_number,
      invoice_man_name: data.invoice_man_name || '',
    })
    initialContractId.value = data.contract
    customerOptions.value = mergeSelectedOption(customerOptions.value, data.customer, data.customer_name)
    const current = {
      id: data.contract,
      contract_number: data.contract_number,
      invoice_balance: 0,
      attachment: '',
    }
    await loadContractOptions(data.customer, current)
  } catch {}
}

const handleSave = async () => {
  if (!form.customer) { ElMessage.warning('请选择客户名称'); return }
  if (!form.contract) { ElMessage.warning('请选择合同编号'); return }
  if (!form.date) { ElMessage.warning('请选择开票日期'); return }
  if (!form.amount || Number(form.amount) <= 0) { ElMessage.warning('请输入发票金额'); return }
  if (!form.invoice_number) { ElMessage.warning('请输入发票号'); return }
  saving.value = true
  try {
    const payload = {
      customer: form.customer,
      contract: form.contract,
      date: form.date,
      amount: form.amount,
      invoice_number: form.invoice_number,
    }
    const url = form.id ? `/invoice/${form.id}/` : '/invoice/'
    const method = form.id ? 'put' : 'post'
    await request[method](url, payload)
    ElMessage.success('保存成功')
    router.push('/invoice')
  } catch (e) {
    console.error('Save error:', e)
    const msg = e?.response?.data?.detail || e?.message || '保存失败，请重试'
    ElMessage.error(typeof msg === 'string' ? msg : JSON.stringify(msg))
    saving.value = false
  }
}

const goBack = () => router.push('/invoice')

onMounted(loadData)
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.form-card :deep(.el-form) { width: 100%; }
.footer-actions {
  margin-top: 20px; padding-top: 16px;
  border-top: 1px solid #e4e7ed;
  display: flex; justify-content: flex-end; gap: 8px;
}
.option-balance { float: right; margin-left: 16px; color: #909399; font-size: 12px; }
.contract-meta {
  display: flex; align-items: center; gap: 14px;
  margin-top: 4px; color: #606266; font-size: 12px; line-height: 1.5;
}
.contract-meta strong { color: #e6a23c; }
</style>
