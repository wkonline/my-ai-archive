<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑项目铭牌' : '新增项目铭牌' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card" v-loading="loading">
      <el-form label-width="100px" class="project-form">
        <el-form-item label="项目">
          <el-select
            v-model="selectedProject"
            filterable
            clearable
            :disabled="isEdit"
            :placeholder="isEdit ? '请选择项目' : '请选择项目（仅显示未发货且未提交铭牌的产品）'"
            style="width: 100%"
            @change="onProjectChange"
          >
            <el-option
              v-for="item in projects"
              :key="item.project_number"
              :label="projectOptionLabel(item)"
              :value="item.project_number"
            >
              <div class="project-option">
                <span>{{ item.project_number }}</span>
                <span class="project-option-sub">{{ item.customer_name || '未关联客户' }}</span>
              </div>
            </el-option>
          </el-select>
        </el-form-item>
      </el-form>

      <template v-if="project">
        <el-tabs
          v-if="project.products.length > 1"
          v-model="activePlan"
          type="border-card"
          class="product-tabs"
        >
          <el-tab-pane
            v-for="product in project.products"
            :key="product.plan_id"
            :name="String(product.plan_id)"
            :label="tabLabel(product)"
          >
            <ProjectNameplateEditor
              v-if="forms[product.plan_id]"
              :form="forms[product.plan_id]"
              :product="product"
              :project="project"
              @save="saveForm"
              @cancel="goBack"
              @go-label="goLabel"
              @regenerate="regeneratePdf"
            />
          </el-tab-pane>
        </el-tabs>

        <ProjectNameplateEditor
          v-else-if="singleProduct && forms[singleProduct.plan_id]"
          :form="forms[singleProduct.plan_id]"
          :product="singleProduct"
          :project="project"
          @save="saveForm"
          @cancel="goBack"
          @go-label="goLabel"
          @regenerate="regeneratePdf"
        />
      </template>

      <el-empty v-else description="请选择项目后填写项目铭牌" />
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '../../../api/request'
import ProjectNameplateEditor from './ProjectNameplateEditor.vue'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const loading = ref(false)
const projects = ref([])
const selectedProject = ref('')
const project = ref(null)
const activePlan = ref('')
const forms = reactive({})

const singleProduct = computed(() => project.value?.products?.[0] || null)

const projectOptionLabel = (item) => (
  item.customer_name
    ? `${item.project_number} · ${item.customer_name}`
    : item.project_number
)

const tabLabel = (product) => {
  if (product.product_name && product.product_model) {
    return `${product.product_name} · ${product.product_model}`
  }
  return product.product_name || product.product_model || '未命名产品'
}

const loadOptions = async (available = false) => {
  try {
    const data = await request.get('/project-nameplate/options/', {
      params: available ? { available: 1 } : undefined,
      silent: true,
    })
    projects.value = data.projects || []
  } catch {
    projects.value = []
    ElMessage.error('项目列表加载失败，请刷新重试')
  }
}

const loadOrderNumber = async (projectNumber) => {
  const planId = project.value?.products?.[0]?.plan_id
  if (!planId) return
  try {
    const data = await request.get('/project-nameplate/order-number/', {
      params: { plan: planId }, silent: true,
    })
    if (selectedProject.value !== projectNumber) return
    Object.values(forms).forEach(form => {
      if (!form.id) form.order_number = data.order_number || form.order_number
    })
  } catch { /* 读取失败时保留选项接口返回的合同顺序号 */ }
}

const hydrateForm = async (product) => {
  const form = forms[product.plan_id]
  if (!form) return
  if (product.nameplate_id) {
    try {
      const data = await request.get(
        `/project-nameplate/${product.nameplate_id}/`, { silent: true })
      form.id = data.id
      form.content = data.content || ''
      form.order_number = data.order_number || form.order_number
      form.power = data.power || ''
      form.frequency = data.frequency || ''
      form.factory_date = data.factory_date || ''
    } catch { /* 记录读取失败时保留空表单，用户可重新填写 */ }
  }
  try {
    const data = await request.get('/product-label/lookup/', {
      params: { product: product.product_id }, silent: true,
    })
    if (data?.id) {
      form.label = data
      form.hasLabel = true
      if (!form.power) form.power = data.power || ''
      if (!form.frequency) form.frequency = data.frequency || ''
    } else {
      form.label = null
      form.hasLabel = false
    }
  } catch {
    form.label = null
    form.hasLabel = false
  }
}

const onProjectChange = async (value, preferredPlanId = null) => {
  project.value = projects.value.find(
    item => item.project_number === value) || null
  Object.keys(forms).forEach(key => delete forms[key])
  activePlan.value = ''
  if (!project.value) return
  for (const product of project.value.products) {
    forms[product.plan_id] = {
      plan_id: product.plan_id,
      id: product.nameplate_id || null,
      content: '',
      order_number: project.value.order_number || '',
      power: '',
      frequency: '',
      factory_date: '',
      label: null,
      hasLabel: false,
      saving: false,
      pdfGenerating: false,
    }
  }
  const preferred = project.value.products.find(
    product => product.plan_id === preferredPlanId)
  activePlan.value = String(
    (preferred || project.value.products[0])?.plan_id || '')
  loading.value = true
  try {
    await Promise.all(project.value.products.map(hydrateForm))
    await loadOrderNumber(value)
  } finally {
    loading.value = false
  }
}

const saveForm = async (form) => {
  if (!form.hasLabel) {
    ElMessage.warning('请到铭牌管理中添加产品铭牌信息')
    return
  }
  if (!form.factory_date) {
    ElMessage.warning('请选择出厂日期')
    return
  }
  form.saving = true
  try {
    const payload = {
      plan: form.plan_id,
      content: form.content?.trim() || '',
      order_number: form.order_number || '',
      power: form.power?.trim() || '',
      frequency: form.frequency?.trim() || '',
      factory_date: form.factory_date,
    }
    const data = form.id
      ? await request.put(`/project-nameplate/${form.id}/`, payload)
      : await request.post('/project-nameplate/', payload)
    form.id = data.id
    form.power = data.power || form.power
    form.frequency = data.frequency || form.frequency
    showPdfResult(data.pdf, '保存成功')
  } finally {
    form.saving = false
  }
}

const showPdfResult = (pdf, prefix) => {
  if (!pdf) {
    ElMessage.success(prefix)
  } else if (pdf.generated) {
    ElMessage.success(`${prefix}，铭牌 PDF 已生成（${pdf.pages || 1} 页）`)
  } else if (pdf.error) {
    ElMessage.warning(`${prefix}，但 PDF 生成失败：${pdf.error}`)
  } else {
    ElMessage.success(prefix)
  }
}

const regeneratePdf = async (form) => {
  if (!form.id) return
  form.pdfGenerating = true
  try {
    const data = await request.post(
      `/project-nameplate/${form.id}/generate-pdf/`)
    showPdfResult(data.pdf, '重新生成')
  } finally {
    form.pdfGenerating = false
  }
}

const loadEdit = async () => {
  loading.value = true
  try {
    const record = await request.get(`/project-nameplate/${route.params.id}/`)
    await loadOptions()
    const target = projects.value.find(
      item => item.products.some(product => product.plan_id === record.plan))
    if (!target) {
      ElMessage.warning('未找到项目铭牌对应的项目')
      return
    }
    selectedProject.value = target.project_number
    await onProjectChange(target.project_number, record.plan)
  } finally {
    loading.value = false
  }
}

const goLabel = () => router.push('/product-label/new')
const goBack = () => router.push('/shipping-docs')

onMounted(() => {
  if (isEdit.value) loadEdit()
  else loadOptions(true)
})
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.project-form { max-width: 720px; }
.product-tabs { margin-top: 8px; }
.project-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.project-option-sub { color: #a8abb2; font-size: 12px; }
</style>
