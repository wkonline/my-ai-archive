<template>
  <div>
    <el-page-header @back="goBack" class="page-header">
      <template #content>
        <span class="page-title">{{ isEdit ? '编辑角色' : '新增角色' }}</span>
      </template>
    </el-page-header>

    <el-card shadow="never" class="form-card">
      <el-form :model="form" ref="formRef" label-width="80px">
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item label="角色标识" required>
              <el-input v-model="form.key" :disabled="isEdit" placeholder="如：sales2" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="角色名称" required>
              <el-input v-model="form.name" placeholder="如：销售组长" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>

      <el-alert
        v-if="isAdminRole"
        class="admin-tip"
        type="warning"
        :closable="false"
        show-icon
        title="管理员角色固定拥有全部权限和栏目，这里只改中文名"
      />

      <el-tabs v-if="!isAdminRole" v-model="activeTab" class="role-tabs">
        <el-tab-pane label="菜单栏目" name="menus">
          <div class="perm-groups">
            <div v-for="group in menuGroupList" :key="group.path || group.name" class="perm-group">
              <div class="perm-group-title">
                <el-checkbox v-model="group._all" @change="toggleGroupMenus(group)">全选「{{ group.name }}」</el-checkbox>
                <el-tag v-if="group.is_visible === false" size="small" type="info" effect="plain">分组已隐藏</el-tag>
                <span class="perm-count">{{ group._checkedCount }}/{{ group.items.length }}</span>
              </div>
              <el-row :gutter="8">
                <el-col v-for="item in group.items" :key="item.title" :span="4">
                  <el-checkbox v-model="item._checked" @change="syncMenusFromFlags(group)">
                    {{ item.display_title || item.title }}
                    <el-tag v-if="item.is_visible === false" size="small" type="info" effect="plain">已隐藏</el-tag>
                  </el-checkbox>
                </el-col>
              </el-row>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="权限" name="perms">
          <div class="perm-groups">
            <div v-for="group in permGroupList" :key="group.name" class="perm-group">
              <div class="perm-group-title">
                <el-checkbox v-model="group._all" @change="toggleGroupPerms(group)">全选「{{ group.name }}」</el-checkbox>
                <span class="perm-count">{{ group._checkedCount }}/{{ group.items.length }}</span>
              </div>
              <el-row :gutter="6">
                <el-col v-for="code in group.items" :key="code" :span="6">
                  <el-checkbox v-model="permSet[code]" @change="updateGroupPermCount(group)">
                    {{ group.labels[code] || permLabel(code) }}
                  </el-checkbox>
                </el-col>
              </el-row>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>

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
import request from '../../api/request'

const route = useRoute()
const router = useRouter()
const isEdit = computed(() => !!route.params.id)
const isAdminRole = ref(false)
const saving = ref(false)
const activeTab = ref('menus')
const options = ref({ role_names: {}, permission_groups: [], menu_groups: [], all_codes: [], permission_labels: {} })
const form = reactive({ id: null, key: '', name: '', menus: [], permissions: [] })
const permSet = reactive({})
const menuGroupList = ref([])
const permGroupList = ref([])

const permLabel = (code) => (options.value.permission_labels || {})[code] || code

const menuTitleSet = computed(() => {
  const s = new Set()
  ;(form.menus || []).forEach(m => s.add(m.title))
  return s
})

function buildMenuGroups() {
  // 后端按栏目管理当前配置返回分组；title 用于提交，display_title 用于展示
  menuGroupList.value = (options.value.menu_groups || []).map(g => {
    const items = (g.items || []).map(m => ({ ...m, _checked: menuTitleSet.value.has(m.title) }))
    return {
      name: g.name,
      path: g.path,
      is_visible: g.is_visible,
      items,
      _all: items.length > 0 && items.every(i => i._checked),
      _checkedCount: items.filter(i => i._checked).length,
    }
  }).filter(g => g.items.length)
}

function buildPermGroups() {
  // 后端已按业务域分组返回 [{name, items:[{code,label}]}]，且每个码只归属一组
  ;(options.value.all_codes || []).forEach(code => {
    permSet[code] = (form.permissions || []).includes(code)
  })
  permGroupList.value = (options.value.permission_groups || []).map(g => {
    const items = (g.items || []).map(i => i.code)
    const checked = items.filter(c => permSet[c]).length
    return {
      name: g.name,
      items,
      labels: Object.fromEntries((g.items || []).map(i => [i.code, i.label])),
      _checkedCount: checked,
      _all: items.length > 0 && checked === items.length,
    }
  }).filter(g => g.items.length)
}

function toggleGroupMenus(group) {
  group.items.forEach(i => { i._checked = group._all })
  syncMenusFromFlags(group)
}
function syncMenusFromFlags(group) {
  group._all = group.items.every(i => i._checked)
  group._checkedCount = group.items.filter(i => i._checked).length
  // title 是后端 CONO_MENU 的 canonical title，display_title 只用于展示，不能提交
  const picked = new Map()
  menuGroupList.value.forEach(g => g.items.forEach(i => {
    if (i._checked) picked.set(i.title, { title: i.title, url: i.url || '' })
  }))
  form.menus = Array.from(picked.values())
}
function updateGroupPermCount(group) {
  group._checkedCount = group.items.filter(c => permSet[c]).length
  group._all = group._checkedCount === group.items.length
}
function toggleGroupPerms(group) {
  group.items.forEach(c => { permSet[c] = group._all })
  updateGroupPermCount(group)
}

async function loadOptions() {
  const d = await request.get('/auth-role/permission-options/')
  options.value = d
}

const loadData = async () => {
  await loadOptions()
  if (isEdit.value) {
    try {
      const data = await request.get(`/auth-role/${route.params.id}/`)
      Object.assign(form, { id: data.id, key: data.key || '', name: data.name || '', menus: data.menus || [], permissions: data.permissions || [] })
      isAdminRole.value = data.key === 'admin'
    } catch {}
  }
  Object.keys(permSet).forEach(k => delete permSet[k])
  buildMenuGroups()
  buildPermGroups()
}

async function handleSave() {
  if (!form.key) { ElMessage.warning('请输入角色标识'); return }
  if (!form.name) { ElMessage.warning('请输入角色名称'); return }
  if (isAdminRole.value) {
    // 管理员的权限/栏目由后端按 settings 同步，提交也没用，只提交中文名
    saving.value = true
    try {
      await request.put(`/auth-role/${form.id}/`, { name: form.name })
      ElMessage.success('保存成功')
      router.push('/auth/role')
    } finally { saving.value = false }
    return
  }
  const perms = Object.keys(permSet).filter(c => permSet[c])
  form.permissions = perms
  saving.value = true
  try {
    const payload = { key: form.key, name: form.name, menus: form.menus, permissions: form.permissions }
    if (form.id) await request.put(`/auth-role/${form.id}/`, payload)
    else await request.post('/auth-role/', payload)
    ElMessage.success('保存成功')
    router.push('/auth/role')
  } finally { saving.value = false }
}

const goBack = () => router.push('/auth/role')

onMounted(loadData)
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-title { font-size: 18px; font-weight: 700; color: var(--text-main); }
.form-card { width: 100%; }
.role-tabs { margin-top: 8px; }
.admin-tip { margin-top: 8px; }
.perm-groups { max-height: 500px; overflow-y: auto; padding-right: 4px; }
.perm-group { margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px dashed #ebeef5; }
.perm-group-title { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
.perm-count { font-size: 12px; color: #909399; }
.footer-actions { margin-top: 20px; padding-top: 16px; border-top: 1px solid #e4e7ed; display: flex; justify-content: flex-end; gap: 8px; }
</style>
