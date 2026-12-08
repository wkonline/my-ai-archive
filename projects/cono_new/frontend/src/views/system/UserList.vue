<template>
  <div>
    <el-card shadow="never" class="toolbar-card">
      <div class="toolbar-row">
        <el-button class="btn-add" @click="openAdd"><el-icon><Plus /></el-icon>&nbsp;新建用户</el-button>
        <span class="spacer"></span>
        <el-input v-model="search" placeholder="搜索姓名或手机..." clearable style="width:240px" @keyup.enter="onSearch">
          <template #append><el-button type="primary" @click="onSearch"><el-icon><Search /></el-icon></el-button></template>
        </el-input>
      </div>
    </el-card>

    <el-card shadow="never">
      <template #header>
        <span class="card-title"><el-icon><List /></el-icon> 用户列表</span>
      </template>
      <el-table :data="list" stripe border v-loading="loading">
        <el-table-column prop="order_number" label="序号" width="60" align="center" fixed />
        <el-table-column prop="username" label="姓名" min-width="110" />
        <el-table-column prop="gender_display" label="性别" width="60" align="center" />
        <el-table-column prop="id_number" label="身份证号" min-width="175" show-overflow-tooltip />
        <el-table-column prop="phone" label="手机" width="120" />
        <el-table-column prop="department_name" label="所属部门" min-width="115" />
        <el-table-column prop="role_display" label="角色" width="100" />
        <el-table-column prop="create_date" label="入职时间" width="105" align="center" />
        <el-table-column label="操作" class-name="op-cell" width="310" fixed="right" :show-overflow-tooltip="false">
          <template #default="{ row }"><el-button v-if="isAdmin" class="op-btn op-perm" size="small" @click="openPermission(row)"><el-icon><Lock /></el-icon>&nbsp;权限</el-button>
            <el-button v-if="isAdmin" class="op-btn op-reset" size="small" @click="handleReset(row)"><el-icon><Key /></el-icon>&nbsp;重置密码</el-button>
            <el-button class="op-btn op-edit" size="small" @click="openEdit(row)"><el-icon><Edit /></el-icon>&nbsp;编辑</el-button>
            <el-button class="op-btn op-delete" size="small" @click="handleDelete(row)"><el-icon><Delete /></el-icon>&nbsp;删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination-row">
        <el-pagination v-model:current-page="page" :page-size="PAGE_SIZE" :total="total" layout="total, prev, pager, next" @current-change="fetchList" />
      </div>
    </el-card>

    <el-dialog v-model="resetVisible" title="密码已重置" width="460px" :close-on-click-modal="false">
      <el-alert type="warning" :closable="false" show-icon class="reset-tip">
        请立即复制并转交用户。关闭后无法再次查看该密码。
      </el-alert>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="登录账号">
          <span class="mono">{{ resetResult.username }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="新密码">
          <span class="mono reset-pwd">{{ resetResult.password }}</span>
        </el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button @click="copyCredential">复制账号密码</el-button>
        <el-button type="primary" @click="copyNotice">复制通知内容</el-button>
        <el-button @click="resetVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Search, List, Edit, Delete, Lock, Key } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import request from '../../api/request'
import { requirePerm } from '../../utils/perm'
import { copyText } from '../../utils/clipboard'
import { useUserStore } from '../../stores/user'
import { useSystemSettingStore } from '../../stores/systemSetting'

const router = useRouter()
const userStore = useUserStore()
const settingStore = useSystemSettingStore()
const isAdmin = computed(() => userStore.isAdmin)
const list = ref([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const search = ref('')
// 后端未带 page_size 时会读系统设置；用户管理固定 50 条，避免设置成 15 时
// 列表只显示 15 条、分页却按 50 计算导致后面的记录翻不到。
const PAGE_SIZE = 50

const fetchList = async () => {
  loading.value = true
  try {
    const params = { page: page.value, page_size: PAGE_SIZE }
    if (search.value) params.search = search.value
    const data = await request.get('/user/', { params })
    list.value = (data.results || data).map((item, idx) => ({ ...item, order_number: (page.value - 1) * PAGE_SIZE + idx + 1 }))
    total.value = data.count || list.value.length
  } finally { loading.value = false }
}

const onSearch = () => { page.value = 1; fetchList() }
const openAdd = () => { if (!requirePerm(['user_add'], '新建用户')) return; router.push('/user/new') }
const openEdit = (row) => { if (!requirePerm(['user_edit'], '编辑用户')) return; router.push(`/user/edit/${row.id}`) }
const openPermission = (row) => { if (!requirePerm(['auth_user_permission'], '配置用户权限')) return; router.push(`/user/permission/${row.id}`) }
const handleDelete = async (row) => {
  if (!requirePerm(['user_delete'], '删除用户')) return
  try {
    await ElMessageBox.confirm('确定删除该用户吗？删除后不可恢复。', '删除确认', { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' })
  } catch { return }
  try {
    await request.delete(`/user/${row.id}/`)
    ElMessage.success('删除成功')
    fetchList()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  }
}

const resetVisible = ref(false)
const resetResult = ref({ username: '', password: '' })

const handleReset = async (row) => {
  if (!isAdmin.value) { ElMessage.warning('只有管理员可以重置密码'); return }
  try {
    await ElMessageBox.confirm(
      `确定重置「${row.username}」的密码吗？系统会生成一个随机密码，原密码立即失效。`,
      '重置密码', { type: 'warning', confirmButtonText: '重置', cancelButtonText: '取消' })
  } catch { return }
  try {
    const data = await request.post(`/user/${row.id}/reset-password/`)
    resetResult.value = { username: data.username, password: data.password }
    resetVisible.value = true
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '重置失败')
  }
}

const noticeText = () => [
  `【${settingStore.siteTitle}】`,
  `登录账号：${resetResult.value.username}`,
  `登录密码：${resetResult.value.password}`,
  `请登录后尽快修改密码。`,
].join('\n')

async function copyWithFeedback(text, okMsg) {
  const ok = await copyText(text)
  if (ok) ElMessage.success(okMsg)
  else ElMessage.error('复制失败，请手动选中文本复制')
}

const copyCredential = () => copyWithFeedback(
  `账号：${resetResult.value.username}\n密码：${resetResult.value.password}`, '账号密码已复制')

const copyNotice = () => copyWithFeedback(noticeText(), '通知内容已复制，可直接发给用户')

onMounted(fetchList)
</script>
<style scoped>
.toolbar-card { margin-bottom: 12px; }
.toolbar-row { display: flex; align-items: center; gap: 8px; }
.spacer { flex: 1; }
.card-title { display: inline-flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: var(--text-main); }
.pagination-row { margin-top: 12px; display: flex; justify-content: flex-end; }
.reset-tip { margin-bottom: 14px; }
/* 密码要能被逐字核对，等宽字体 + 字距避免 l/1、O/0 看混 */
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.reset-pwd { font-size: 16px; font-weight: 600; letter-spacing: 1px; color: var(--navy-700); user-select: all; }
</style>
