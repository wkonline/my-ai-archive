<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑型号' : '新增型号' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" ref="formRef" label-width="100px">
        <el-divider content-position="left"><el-icon><Box /></el-icon> 产品型号信息</el-divider>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="产品名称" required>
              <el-select v-model="form.productcategory" filterable style="width:100%">
                <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="产品型号" required>
              <el-input v-model="form.model" placeholder="如：KLD-500" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="仓库" required>
              <el-select v-model="form.warehouse" filterable style="width:100%">
                <el-option v-for="w in warehouses" :key="w.id" :label="w.name" :value="w.id" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="产品描述">
              <el-input v-model="form.description" type="textarea" :rows="2" placeholder="选填" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <el-divider content-position="left"><el-icon><Picture /></el-icon> 产品图片</el-divider>
      <div v-if="!isEdit" class="images-empty">保存产品后，可在编辑页添加产品图片。</div>
      <div v-else class="images-wrap">
        <div class="image-list">
          <div v-for="img in images" :key="img.id" class="image-item">
            <el-image
              :src="img.data_url || img.fallbackSrc || mediaUrl(img.url)"
              :preview-src-list="images.map(i => i.data_url || i.fallbackSrc || mediaUrl(i.url))"
              fit="cover"
              class="image-thumb"
              preview-teleported
              @error="loadImageFallback(img)"
            />
            <el-button class="image-delete" type="danger" circle size="small" @click="handleDeleteImage(img)">
              <el-icon><Close /></el-icon>
            </el-button>
          </div>
          <el-upload
            class="image-upload"
            :show-file-list="false"
            accept="image/*"
            :http-request="handleUploadImage"
            :disabled="uploading"
          >
            <div class="image-add">
              <el-icon v-if="!uploading"><Plus /></el-icon>
              <el-icon v-else class="is-loading"><Loading /></el-icon>
              <span>{{ uploading ? '上传中…' : '添加图片' }}</span>
            </div>
          </el-upload>
        </div>
        <div class="images-hint">支持 JPG / PNG / WEBP / GIF / BMP / TIFF / HEIC / AVIF，单张不超过 20MB；手机浏览器可直接拍照上传。</div>
      </div>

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
import { ElMessage, ElMessageBox } from 'element-plus'
import { Box, Picture, Plus, Close, Loading } from '@element-plus/icons-vue'
import request from '../../api/request'
import { mediaUrl, mediaFallback } from '../../utils/media'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const saving = ref(false)
const formRef = ref()
const form = reactive({ id: null, productcategory: null, model: '', warehouse: null, description: '' })
const categories = ref([])
const warehouses = ref([])
const images = ref([])
const uploading = ref(false)

const loadData = async () => {
  try {
    categories.value = (await request.get('/productcategory/?page_size=200', { silent: true })).results || []
    warehouses.value = (await request.get('/warehouse/?page_size=200', { silent: true })).results || []
  } catch {}
  if (!isEdit.value) return
  try {
    const data = await request.get(`/product/${route.params.id}/?with_image_data=1`)
    Object.assign(form, {
      id: data.id, productcategory: data.productcategory || null, model: data.model || '',
      warehouse: data.warehouse || null, description: data.description || '',
    })
    images.value = data.images || []
    images.value.forEach(loadImageFallback)
  } catch {}
}

const loadImageFallback = async (img) => {
  if (!img?.url || img.fallbackSrc || img.fallbackLoading) return
  img.fallbackLoading = true
  try {
    const dataUrl = await mediaFallback(img.url)
    if (dataUrl) img.fallbackSrc = dataUrl
  } catch (e) {
    // 保留占位，不打断页面
  } finally {
    img.fallbackLoading = false
  }
}

const handleUploadImage = async (options) => {
  const file = options?.file
  if (!file || !form.id) return
  if (file.size > 20 * 1024 * 1024) {
    ElMessage.warning('图片不能超过 20MB')
    return
  }
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const data = await request.post(`/product/${form.id}/images/`, fd, { timeout: 120000 })
    images.value.push(data)
    loadImageFallback(data)
    options.onSuccess?.(data)
    ElMessage.success('图片已上传')
  } catch (e) {
    options.onError?.(e)
    // request 拦截器已提示具体错误
  } finally {
    uploading.value = false
  }
}

const handleDeleteImage = async (img) => {
  try {
    await ElMessageBox.confirm('确定删除这张产品图片吗？', '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消',
    })
  } catch { return }
  try {
    await request.delete(`/product/${form.id}/images/${img.id}/`)
    images.value = images.value.filter(item => item.id !== img.id)
    ElMessage.success('图片已删除')
  } catch (e) {
    // request 拦截器已提示具体错误
  }
}

const handleSave = async () => {
  if (!form.productcategory) { ElMessage.warning('请选择产品名称'); return }
  if (!form.model) { ElMessage.warning('请填写产品型号'); return }
  if (!form.warehouse) { ElMessage.warning('请选择仓库'); return }
  saving.value = true
  try {
    if (form.id) await request.put(`/product/${form.id}/`, form)
    else await request.post('/product/', form)
    ElMessage.success('保存成功')
    router.push('/product')
  } finally { saving.value = false }
}

const goBack = () => router.push('/product')

onMounted(loadData)
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.footer-actions { margin-top: 20px; padding-top: 16px; border-top: 1px solid #e4e7ed; display: flex; justify-content: flex-end; gap: 8px; }
.images-empty { color: #909399; font-size: 13px; }
.images-wrap { margin-bottom: 4px; }
.image-list { display: flex; flex-wrap: wrap; gap: 12px; }
.image-item { position: relative; width: 104px; height: 104px; }
.image-thumb { width: 104px; height: 104px; border-radius: 8px; border: 1px solid #e4e7ed; display: block; }
.image-delete { position: absolute; top: -8px; right: -8px; }
.image-upload { width: 104px; height: 104px; }
.image-add { width: 104px; height: 104px; border: 1px dashed #c0c4cc; border-radius: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px; color: #909399; font-size: 12px; background: #fafafa; transition: border-color .2s, color .2s; }
.image-add:hover { border-color: #0078e0; color: #0078e0; }
.images-hint { margin-top: 8px; font-size: 12px; color: #909399; }
</style>
