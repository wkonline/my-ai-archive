<template>
  <el-select
    :model-value="product"
    filterable
    remote
    clearable
    default-first-option
    :remote-method="search"
    :loading="loading"
    :placeholder="placeholder"
    style="width:100%"
    @change="onChange"
    @visible-change="onVisibleChange"
  >
    <el-option
      v-for="item in options"
      :key="item.id"
      :label="optionLabel(item)"
      :value="item.id"
    />
  </el-select>
</template>

<script setup>
import { ref, watch } from 'vue'
import request from '../api/request'

const props = defineProps({
  category: { type: [Number, String], default: null },
  product: { type: [Number, String], default: null },
  placeholder: { type: String, default: '输入产品名称或型号搜索' },
  products: { type: Array, default: null },
  categoryIds: { type: Array, default: null },
})
const emit = defineEmits(['update:category', 'update:product', 'selected'])

const options = ref([])
const selectedProduct = ref(null)
const loading = ref(false)
let requestSeq = 0

const optionLabel = (item) => (
  item.category_name ? `${item.category_name} · ${item.model}` : item.model
)

const mergeSelected = (list) => {
  const rows = list || []
  if (!selectedProduct.value || rows.some(item => item.id === selectedProduct.value.id)) {
    return rows
  }
  return [selectedProduct.value, ...rows]
}

const filterLocal = (keyword = '') => {
  const term = (keyword || '').trim().toLowerCase()
  let rows = props.products || []
  if (props.categoryIds?.length) {
    const allowed = new Set(props.categoryIds.map(String))
    rows = rows.filter(item => allowed.has(String(item.productcategory)))
  }
  if (term) {
    rows = rows.filter(item => (
      `${item.model || ''} ${item.category_name || ''}`.toLowerCase().includes(term)
    ))
  }
  return rows.slice(0, 50)
}

const loadOptions = async (keyword = '') => {
  if (props.products) {
    options.value = mergeSelected(filterLocal(keyword))
    return
  }
  const seq = ++requestSeq
  loading.value = true
  try {
    const params = { page_size: 50 }
    if (keyword) params.keyword = keyword
    else if (props.category) params.productcategory = props.category
    const data = await request.get('/product/', { params, silent: true })
    if (seq !== requestSeq) return
    options.value = mergeSelected(data.results || data || [])
  } catch {
    if (seq === requestSeq) options.value = mergeSelected([])
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

const search = (keyword) => loadOptions((keyword || '').trim())

const onVisibleChange = (visible) => {
  if (visible) loadOptions('')
}

const onChange = async (id) => {
  if (!id) {
    selectedProduct.value = null
    emit('update:category', null)
    emit('update:product', null)
    emit('selected', null)
    return
  }
  let item = options.value.find(row => row.id === id)
  if (!item) {
    try {
      item = await request.get(`/product/${id}/`, { silent: true })
    } catch {
      return
    }
  }
  selectedProduct.value = item
  options.value = mergeSelected(options.value)
  emit('update:category', item.productcategory)
  emit('update:product', item.id)
  emit('selected', item)
}

watch(() => props.product, async (id) => {
  if (!id) {
    selectedProduct.value = null
    return
  }
  const existing = options.value.find(item => item.id === id)
    || props.products?.find(item => item.id === id)
  if (existing) {
    selectedProduct.value = existing
    options.value = mergeSelected(options.value)
    return
  }
  try {
    const item = await request.get(`/product/${id}/`, { silent: true })
    if (item?.id) {
      selectedProduct.value = item
      options.value = mergeSelected(options.value)
    }
  } catch {}
}, { immediate: true })

watch(
  () => [props.products, props.categoryIds],
  () => { if (props.products) loadOptions('') },
  { deep: true },
)
</script>
