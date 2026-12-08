<template>
  <div class="page-wrap">
    <el-card shadow="never" class="form-card">
      <el-divider content-position="left"><el-icon><Edit /></el-icon> 修改个人资料</el-divider>
      <el-form :model="form" ref="formRef" :rules="rules" label-width="110px" class="profile-form">
        <el-form-item label="头像">
          <div class="avatar-editor">
            <img v-if="form.avatar" :src="form.avatar" class="avatar-preview" alt="头像" />
            <div v-else class="avatar-preview avatar-placeholder">{{ initials }}</div>
            <div class="avatar-actions">
              <el-upload
                :show-file-list="false"
                :http-request="uploadAvatar"
                accept="image/png,image/jpeg,image/webp,image/gif"
              >
                <el-button type="primary" plain :loading="uploading">上传自定义头像</el-button>
              </el-upload>
              <el-button v-if="form.avatar" plain @click="form.avatar = ''">使用默认头像</el-button>
            </div>
          </div>
        </el-form-item>
        <el-form-item label="系统头像">
          <div class="avatar-grid">
            <button
              v-for="a in visibleSystemAvatars"
              :key="a"
              type="button"
              class="avatar-option"
              :class="{ active: form.avatar === a }"
              @click="form.avatar = a"
            >
              <img :src="a" alt="系统头像" loading="lazy" />
            </button>
          </div>
          <div v-if="systemAvatars.length > 12" class="avatar-more">
            <el-button link type="primary" @click="showAllSystemAvatars = !showAllSystemAvatars">
              {{ showAllSystemAvatars ? '收起' : `更多（共 ${systemAvatars.length} 个）` }}
            </el-button>
          </div>
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="form.username" readonly />
        </el-form-item>
        <el-form-item label="性别" prop="gender">
          <el-radio-group v-model="form.gender">
            <el-radio value="1">男</el-radio>
            <el-radio value="2">女</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="手机" prop="phone">
          <el-input v-model="form.phone" placeholder="请输入手机号" maxlength="11" show-word-limit />
          <div class="field-hint">用于登录和联系</div>
        </el-form-item>
        <el-form-item label="身份证号" prop="id_number">
          <el-input v-model="form.id_number" placeholder="请输入18位身份证号" maxlength="18" show-word-limit />
          <div class="field-hint">用于实名</div>
        </el-form-item>
        <el-form-item label="地址" prop="address">
          <el-input v-model="form.address" placeholder="请输入地址" maxlength="128" show-word-limit />
          <div class="field-hint">用于寄送</div>
        </el-form-item>
        <el-divider content-position="left">组织信息</el-divider>
        <el-form-item label="所属部门">
          <el-input :model-value="org.department || '-'" readonly />
        </el-form-item>
        <el-form-item label="所属角色">
          <el-input :model-value="org.role || '-'" readonly />
        </el-form-item>
        <el-form-item label="入职时间">
          <el-input :model-value="org.create_date || '-'" readonly />
        </el-form-item>
        <div class="form-hint">部门、角色、入职时间由管理员在「更多 → 用户管理」中分配。</div>
      </el-form>
      <div class="footer-actions">
        <el-button @click="router.push('/user/me')">返回</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">保存修改</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Edit } from '@element-plus/icons-vue'
import request from '../../api/request'
import { useUserStore } from '../../stores/user'

const router = useRouter()
const userStore = useUserStore()

const formRef = ref()
const saving = ref(false)
const uploading = ref(false)
const systemAvatars = ref([])
const showAllSystemAvatars = ref(false)
const org = reactive({ department: '', role: '', create_date: '' })
const form = reactive({
  username: '',
  gender: '',
  phone: '',
  id_number: '',
  address: '',
  avatar: '',
})
const initials = computed(() => (form.username || 'U').charAt(0).toUpperCase())

const rules = {
  phone: [{ required: true, message: '请输入手机号', trigger: 'blur' }],
  id_number: [{ required: true, message: '请输入身份证号', trigger: 'blur' }],
  address: [{ required: true, message: '请输入地址', trigger: 'blur' }],
}

const visibleSystemAvatars = computed(() => {
  if (showAllSystemAvatars.value) return systemAvatars.value
  const list = systemAvatars.value.slice(0, 12)
  if (form.avatar && systemAvatars.value.includes(form.avatar) &&
      !list.includes(form.avatar) && list.length) {
    list[list.length - 1] = form.avatar
  }
  return list
})

const fetchData = async () => {
  const me = await request.get('/user/me/').catch(() => null)
  if (me) {
    form.username = me.username || ''
    form.gender = me.gender ? String(me.gender) : ''
    form.phone = me.phone || ''
    form.id_number = me.id_number || ''
    form.address = me.address || ''
    form.avatar = me.avatar || ''
    org.department = me.department_name || ''
    org.role = me.role_display || me.role || ''
    org.create_date = me.create_date || ''
  }
}

const uploadAvatar = async ({ file }) => {
  if (!file) return
  const fd = new FormData()
  fd.append('file', file)
  uploading.value = true
  try {
    const data = await request.post('/user/avatar/', fd)
    form.avatar = data.avatar
    ElMessage.success('头像上传成功')
  } catch (e) {
    // 错误提示由 request 拦截器统一弹出
  } finally {
    uploading.value = false
  }
}

const handleSave = async () => {
  try {
    await formRef.value?.validate()
  } catch {
    return
  }
  saving.value = true
  try {
    await request.post('/user/profile/', {
      phone: form.phone,
      id_number: form.id_number,
      address: form.address,
      gender: Number(form.gender) || undefined,
      avatar: form.avatar || '',
    })
    ElMessage.success('个人资料修改成功')
    const fresh = await request.get('/user/me/')
    if (fresh) {
      localStorage.setItem('user_info', JSON.stringify(fresh))
      userStore.user = fresh
    }
    router.push('/user/me')
  } catch (e) {
    const err = e?.response?.data
    if (err && typeof err === 'object' && !err.detail) {
      ElMessage.error(Object.values(err).flat().join('、') || '修改失败')
    } else {
      ElMessage.error(err?.detail || '修改失败')
    }
  } finally {
    saving.value = false
  }
}

const loadSystemAvatars = async () => {
  try {
    const res = await fetch('/QQimage/manifest.json')
    if (!res.ok) return
    const list = await res.json()
    systemAvatars.value = Array.isArray(list) ? list.map(p => `/${p}`) : []
  } catch {
    // 清单缺失时保持为空，不影响上传自定义头像
  }
}

onMounted(() => {
  fetchData()
  loadSystemAvatars()
})
</script>

<style scoped>
.page-wrap { width: 100%; max-width: none; }
.form-card { width: 100%; padding: 10px 0; }
.full-width { width: 100%; }
.footer-actions {
  margin-top: 10px;
  padding-top: 16px;
  border-top: 1px solid #e4e7ed;
  display: flex;
  justify-content: center;
  gap: 12px;
}
.avatar-editor { display: flex; align-items: center; gap: 16px; }
.avatar-preview {
  width: 80px; height: 80px;
  border-radius: 8px;
  object-fit: cover;
  border: 1px solid #e4e7ed;
  background: #f5f7fa;
}
.avatar-placeholder {
  display: flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, #0078e0, #67c23a);
  color: #fff; font-size: 30px; font-weight: 600;
}
.avatar-actions { display: flex; flex-direction: column; gap: 8px; align-items: flex-start; }
.avatar-grid { display: flex; flex-wrap: wrap; gap: 8px; }
.avatar-option {
  width: 52px; height: 52px;
  padding: 0;
  border: 2px solid transparent;
  border-radius: 8px;
  background: none;
  cursor: pointer;
  overflow: hidden;
}
.avatar-option img {
  width: 100%; height: 100%;
  display: block;
  object-fit: cover;
  border-radius: 8px;
}
.avatar-option.active { border-color: var(--el-color-primary); }
.avatar-option:hover { border-color: var(--el-color-primary-light-5); }
.avatar-more { margin-top: 8px; }
.field-hint { width: 100%; margin-top: 2px; font-size: 12px; color: var(--el-text-color-secondary); }
.form-hint { margin: 0 0 12px 110px; font-size: 12px; color: var(--el-text-color-secondary); }
</style>
