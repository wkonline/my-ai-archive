<template>
  <div>
    <el-tabs v-model="activeTab" class="api-tabs">
      <el-tab-pane label="凭证管理" name="credentials">
        <el-card shadow="never" class="toolbar-card">
          <div class="toolbar-row">
            <el-button v-if="canAdd" class="btn-add" @click="openAdd">
              <el-icon><Plus /></el-icon>&nbsp;新增 API 凭证
            </el-button>
            <span class="spacer"></span>
            <el-input
              v-model="search"
              placeholder="搜索名称、Key 或备注..."
              clearable
              style="width:260px"
              @keyup.enter="onSearch"
            >
              <template #append>
                <el-button type="primary" @click="onSearch">
                  <el-icon><Search /></el-icon>
                </el-button>
              </template>
            </el-input>
          </div>
        </el-card>

        <el-card shadow="never">
          <template #header>
            <span class="card-title"><el-icon><Connection /></el-icon> API管理</span>
          </template>

          <el-table :data="list" stripe border v-loading="loading">
            <el-table-column prop="name" label="名称" min-width="150" show-overflow-tooltip />
            <el-table-column prop="role_name" label="权限角色" width="120" />
            <el-table-column label="限流" width="100" align="center">
              <template #default="{ row }">
                {{ row.rate_limit_per_minute ? `${row.rate_limit_per_minute}/分` : '不限' }}
              </template>
            </el-table-column>
            <el-table-column label="IP 白名单" min-width="160" show-overflow-tooltip>
              <template #default="{ row }">{{ row.allowed_ips || '不限' }}</template>
            </el-table-column>
            <el-table-column label="API Key" min-width="250">
              <template #default="{ row }">
                <div class="key-cell">
                  <span class="mono">{{ row.app_key }}</span>
                  <el-button link type="primary" @click="copyText(row.app_key)">
                    <el-icon><CopyDocument /></el-icon>
                  </el-button>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="API Secret" min-width="160">
              <template #default="{ row }">
                <div class="key-cell">
                  <span class="mono">{{ row.secret_masked }}</span>
                  <el-button
                    v-if="canSecret && !row.secret_hashed"
                    link
                    type="primary"
                    @click="viewSecret(row)"
                  >
                    <el-icon><View /></el-icon>
                  </el-button>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="statusType(row)" effect="light">{{ statusText(row) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="过期时间" min-width="170">
              <template #default="{ row }">
                <span :class="{ 'danger-text': row.expired }">{{ formatDateTime(row.expires_at) }}</span>
              </template>
            </el-table-column>
            <el-table-column label="最后使用" min-width="170">
              <template #default="{ row }">{{ formatDateTime(row.last_used_at) }}</template>
            </el-table-column>
            <el-table-column prop="remark" label="备注" min-width="180" show-overflow-tooltip />
            <el-table-column prop="created_by_name" label="创建人" width="110" />
            <el-table-column label="操作" class-name="op-cell" width="280" fixed="right" :show-overflow-tooltip="false">
              <template #default="{ row }">
                <el-button v-if="canEdit" class="op-btn op-edit" size="small" @click="openEdit(row)">
                  <el-icon><Edit /></el-icon>&nbsp;编辑
                </el-button>
                <el-button v-if="canSecret" class="op-btn op-reset" size="small" @click="resetSecret(row)">
                  <el-icon><Refresh /></el-icon>&nbsp;重置
                </el-button>
                <el-button v-if="canDelete" class="op-btn op-delete" size="small" @click="handleDelete(row)">
                  <el-icon><Delete /></el-icon>&nbsp;删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <div class="pagination-row">
            <el-pagination
              v-model:current-page="page"
              :page-size="page_size"
              :total="total"
              layout="total, prev, pager, next"
              @current-change="fetchList"
            />
          </div>
        </el-card>
      </el-tab-pane>

      <el-tab-pane label="接口目录" name="catalog">
        <ApiCatalogPanel />
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="formVisible" :title="form.id ? '编辑 API 凭证' : '新增 API 凭证'" width="560px">
      <el-form :model="form" label-width="96px">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" maxlength="100" show-word-limit placeholder="例如：ERP 对接、数据看板" />
        </el-form-item>
        <el-form-item label="权限角色">
          <el-select v-model="form.role" placeholder="选择调用时使用的角色" style="width:100%">
            <el-option v-for="item in roleOptions" :key="item.key" :label="item.name" :value="item.key" />
          </el-select>
          <div class="form-tip">调用时按该角色授权，不继承创建人的权限。</div>
        </el-form-item>
        <el-form-item label="每分钟限流">
          <el-input-number
            v-model="form.rate_limit_per_minute"
            :min="0"
            :max="10000"
            :step="10"
            style="width:100%"
          />
          <div class="form-tip">0 表示不限制；按单个凭证计数。</div>
        </el-form-item>
        <el-form-item label="IP 白名单">
          <el-input
            v-model="form.allowed_ips"
            type="textarea"
            :rows="2"
            placeholder="留空不限制；支持每行或逗号分隔的 IP/CIDR"
          />
          <div class="form-tip">只允许这些来源地址调用；支持 CIDR，例如 192.168.1.0/24。</div>
        </el-form-item>
        <el-form-item label="过期时间">
          <el-date-picker
            v-model="form.expires_at"
            type="datetime"
            value-format="YYYY-MM-DDTHH:mm:ss"
            placeholder="不填表示永不过期"
            style="width:100%"
          />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="form.is_active" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.remark" type="textarea" :rows="3" placeholder="用途、调用方、负责人等" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="secretVisible" title="API Secret" width="560px" :close-on-click-modal="false">
      <el-alert
        type="warning"
        :closable="false"
        show-icon
        title="Secret 仅在创建或重置时完整显示，请立即复制保存。"
        description="关闭窗口后列表只显示脱敏内容；如遗失请重新生成。"
      />
      <el-input :model-value="visibleSecret" readonly class="secret-input">
        <template #append>
          <el-button @click="copyText(visibleSecret)">复制</el-button>
        </template>
      </el-input>
      <template #footer>
        <el-button type="primary" @click="secretVisible = false">我已保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Connection, Plus, Search, Edit, Delete, CopyDocument, View, Refresh,
} from '@element-plus/icons-vue'
import request from '../../api/request'
import ApiCatalogPanel from './ApiCatalogPanel.vue'
import { useSystemSettingStore } from '../../stores/systemSetting'
import { hasPerm, requirePerm } from '../../utils/perm'

const settingStore = useSystemSettingStore()
const activeTab = ref('credentials')
const list = ref([])
const total = ref(0)
const page = ref(1)
const page_size = computed(() => settingStore.pageSize)
const loading = ref(false)
const saving = ref(false)
const search = ref('')
const formVisible = ref(false)
const secretVisible = ref(false)
const visibleSecret = ref('')
const roleOptions = ref([])
const form = reactive({
  id: null,
  name: '',
  role: 'upkeeper',
  rate_limit_per_minute: 120,
  allowed_ips: '',
  expires_at: '',
  is_active: true,
  remark: '',
})

const canAdd = computed(() => hasPerm('api_management_add'))
const canEdit = computed(() => hasPerm('api_management_edit'))
const canDelete = computed(() => hasPerm('api_management_delete'))
const canSecret = computed(() => hasPerm('api_management_secret'))

const fetchRoles = async () => {
  try {
    const data = await request.get('/auth-role/', {
      params: { page_size: 200 }, silent: true,
    })
    roleOptions.value = data.results || data || []
  } catch {
    roleOptions.value = []
  }
  if (!roleOptions.value.length) {
    roleOptions.value = [{ key: 'upkeeper', name: '售后服务' }]
  }
}

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: page_size.value }
    if (search.value) params.search = search.value
    const data = await request.get('/api-credential/', { params })
    list.value = data.results || data
    total.value = data.count || list.value.length
  } finally {
    loading.value = false
  }
}

const onSearch = () => { page.value = 1; fetchList() }

const openAdd = () => {
  if (!requirePerm('api_management_add', '新增 API 凭证')) return
  Object.assign(form, {
    id: null,
    name: '',
    role: 'upkeeper',
    rate_limit_per_minute: 120,
    allowed_ips: '',
    expires_at: '',
    is_active: true,
    remark: '',
  })
  formVisible.value = true
}

const openEdit = (row) => {
  if (!requirePerm('api_management_edit', '编辑 API 凭证')) return
  Object.assign(form, {
    id: row.id,
    name: row.name || '',
    role: row.role || 'upkeeper',
    rate_limit_per_minute: row.rate_limit_per_minute ?? 120,
    allowed_ips: row.allowed_ips || '',
    expires_at: row.expires_at ? row.expires_at.slice(0, 19) : '',
    is_active: !!row.is_active,
    remark: row.remark || '',
  })
  formVisible.value = true
}

const handleSave = async () => {
  if (!form.name.trim()) {
    ElMessage.warning('请填写名称')
    return
  }
  saving.value = true
  try {
    const payload = {
      name: form.name.trim(),
      role: form.role || 'upkeeper',
      rate_limit_per_minute: form.rate_limit_per_minute ?? 120,
      allowed_ips: form.allowed_ips || '',
      expires_at: form.expires_at || null,
      is_active: form.is_active,
      remark: form.remark || '',
    }
    if (form.id) {
      await request.put(`/api-credential/${form.id}/`, payload)
      ElMessage.success('保存成功')
      formVisible.value = false
    } else {
      const data = await request.post('/api-credential/', payload)
      ElMessage.success('创建成功')
      formVisible.value = false
      showSecret(data.app_secret)
    }
    fetchList()
  } finally {
    saving.value = false
  }
}

const viewSecret = async (row) => {
  if (!requirePerm('api_management_secret', '查看 API Secret')) return
  const data = await request.get(`/api-credential/${row.id}/secret/`)
  showSecret(data.app_secret)
}

const resetSecret = async (row) => {
  if (!requirePerm('api_management_secret', '重置 API Secret')) return
  try {
    await ElMessageBox.confirm(
      '重置后旧 Secret 立即失效，调用方需要同步更新。确定继续吗？',
      '重置 Secret',
      { type: 'warning', confirmButtonText: '重置', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  const data = await request.post(`/api-credential/${row.id}/reset-secret/`)
  showSecret(data.app_secret)
}

const handleDelete = async (row) => {
  if (!requirePerm('api_management_delete', '删除 API 凭证')) return
  try {
    await ElMessageBox.confirm('删除后该凭证将无法恢复，确定删除吗？', '删除确认', {
      type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消',
    })
  } catch {
    return
  }
  await request.delete(`/api-credential/${row.id}/`)
  ElMessage.success('删除成功')
  fetchList()
}

const showSecret = (secret) => {
  visibleSecret.value = secret || ''
  secretVisible.value = true
}

const copyText = async (text) => {
  try {
    await navigator.clipboard.writeText(text || '')
    ElMessage.success('已复制')
  } catch {
    const textarea = document.createElement('textarea')
    textarea.value = text || ''
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
    ElMessage.success('已复制')
  }
}

const statusText = (row) => {
  if (row.expired) return '已过期'
  return row.is_active ? '启用' : '已停用'
}

const statusType = (row) => {
  if (row.expired) return 'danger'
  return row.is_active ? 'success' : 'info'
}

const formatDateTime = (value) => {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN', { hour12: false })
}

onMounted(() => {
  fetchRoles()
  fetchList()
})
</script>

<style scoped>
.api-tabs { margin-bottom: 4px; }
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; }
.spacer { flex: 1; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.key-cell { display: flex; align-items: center; gap: 2px; min-width: 0; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.danger-text { color: var(--el-color-danger); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.secret-input { margin-top: 16px; }
.form-tip { width: 100%; margin-top: 4px; color: var(--text-secondary); font-size: 12px; line-height: 1.4; }
</style>
