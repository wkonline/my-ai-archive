<template>
  <div>
    <el-card shadow="never">
      <template #header>
        <div class="page-head">
          <span class="page-title">数据库管理</span>
          <el-tag v-if="dbInfo?.current" type="info" effect="plain">
            当前连接 {{ dbInfo.current.host }}:{{ dbInfo.current.port }}/{{ dbInfo.current.name }}
          </el-tag>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <el-tab-pane label="备份与恢复" name="backup">
          <div class="toolbar">
            <el-button type="primary" :loading="creating" @click="doCreate">
              <el-icon><FolderOpened /></el-icon>创建备份
            </el-button>
            <el-button @click="refreshAll" :loading="loading">
              <el-icon><Refresh /></el-icon>刷新
            </el-button>
          </div>
          <el-table :data="backups" stripe border v-loading="loading">
            <el-table-column prop="name" label="备份文件" min-width="240" />
            <el-table-column prop="size" label="大小" width="90" align="right" />
            <el-table-column prop="created" label="创建时间" width="170" />
            <el-table-column label="操作" class-name="op-cell" width="120" fixed="right" :show-overflow-tooltip="false">
              <template #default="{ row }">
                <el-button link type="primary" size="small" :loading="restoring === row.name"
                  @click="doRestore(row)">恢复</el-button>
                <el-button link type="danger" size="small" :loading="deleting === row.name"
                  @click="doDelete(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div v-if="!backups.length && !loading" class="empty-tip">
            暂无备份记录，点击「创建备份」生成第一条。
          </div>
        </el-tab-pane>

        <el-tab-pane label="数据库设置" name="settings">
          <el-alert type="warning" :closable="false" show-icon
            title="切换数据库前请确认 NAS 从库复制已追平；切换后新老系统都会连接 NAS。">
            <template #default>
              <div class="alert-text">
                201 完全宕机时，本页面可能无法登录。此时请在 Mac 上执行
                <code>./scripts/sync.sh nas db-promote</code>，或先恢复网络后再操作。
                切换后不要手动重启 <code>cono_db_replica</code>；如需重启，用
                <code>docker compose --env-file deploy/db.env -f deploy/docker-compose.db-replica.yml up -d</code>
                让 <code>DB_READ_ONLY=OFF</code> 生效。
              </div>
            </template>
          </el-alert>

          <el-descriptions :column="2" border class="db-info" v-loading="infoLoading">
            <el-descriptions-item label="当前数据库">
              {{ dbInfo?.current?.host || '-' }}:{{ dbInfo?.current?.port || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="当前库名">
              {{ dbInfo?.current?.name || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="原主库 201">
              {{ dbInfo?.primary?.host || '-' }}:{{ dbInfo?.primary?.port || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="NAS 数据库">
              {{ dbInfo?.nas?.host || '-' }}:{{ dbInfo?.nas?.port || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="NAS 状态">
              <el-tag :type="dbInfo?.nas?.read_only ? 'success' : 'warning'" size="small">
                {{ dbInfo?.nas?.read_only ? '只读从库' : '可写' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="最近备份">
              {{ dbInfo?.latest_backup?.name || '暂无' }}
            </el-descriptions-item>
            <el-descriptions-item label="备份数量">
              {{ dbInfo?.backup_count ?? 0 }} 份
            </el-descriptions-item>
          </el-descriptions>

          <div class="toolbar settings-actions">
            <el-button :loading="testing === 'current'" @click="testTarget('current')">测试当前库</el-button>
            <el-button :loading="testing === 'primary'" @click="testTarget('primary')">测试原主库 201</el-button>
            <el-button :loading="testing === 'nas'" @click="testTarget('nas')">测试 NAS 数据库</el-button>
            <el-button type="warning" :disabled="!dbInfo?.latest_backup" :loading="restoringLatest"
              @click="restoreLatest">恢复最近备份</el-button>
            <el-button type="danger" :disabled="!canSwitch || dbInfo?.is_on_standby"
              @click="openSwitchDialog('standby')">切换到 NAS 数据库</el-button>
            <el-button type="primary" :disabled="!canSwitch || dbInfo?.is_on_primary"
              @click="openSwitchDialog('primary')">切换回原主库 201</el-button>
          </div>

          <el-alert v-if="!canSwitch" type="info" :closable="false" show-icon
            title="切换数据库需要「系统设置 - 编辑」权限。备份和恢复不受影响。" />

          <el-alert v-if="dbInfo?.is_on_standby" type="success" :closable="false" show-icon
            title="当前已经连接 NAS 数据库。201 恢复后可切回原主库，再恢复最近备份补齐数据。" />

          <el-alert v-if="dbInfo?.is_on_primary" type="success" :closable="false" show-icon
            title="当前已经连接原主库 201。若刚从 NAS 切回，请点击「恢复最近备份」补齐最新数据。" />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-dialog v-model="restoreDialogVisible" title="数据库恢复" width="480px" :close-on-click-away="false">
      <div style="padding:10px 0">
        <el-progress v-if="restoreRunning" :percentage="restorePercent" :stroke-width="14" />
        <p class="dialog-tip">{{ restoreMsg }}</p>
      </div>
      <template #footer>
        <el-button v-if="!restoreRunning" type="primary" @click="restoreDialogVisible = false">确定</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="switchDialogVisible" :title="switchTitle" width="520px" :close-on-click-away="false">
      <el-alert type="error" :closable="false" show-icon :title="switchWarning" />
      <el-form label-width="150px" class="switch-form">
        <el-form-item label="NAS MySQL root 密码" required>
          <el-input v-model="switchForm.root_password" type="password" show-password
            autocomplete="new-password" placeholder="只用于本次切换，不会保存" />
        </el-form-item>
        <el-form-item v-if="switchTarget === 'standby'" label="强制切换">
          <el-checkbox v-model="switchForm.force">强制切换（未配置复制、SQL 线程异常或延迟未知时）</el-checkbox>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="switchDialogVisible = false" :disabled="switching">取消</el-button>
        <el-button type="danger" :loading="switching" @click="submitSwitch">确认切换</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { FolderOpened, Refresh } from '@element-plus/icons-vue'
import request from '../../api/request'
import { hasPerm } from '../../utils/perm'

const activeTab = ref('backup')
const backups = ref([])
const loading = ref(false)
const infoLoading = ref(false)
const creating = ref(false)
const restoring = ref(null)
const deleting = ref(null)
const testing = ref('')
const restoringLatest = ref(false)
const switching = ref(false)

const dbInfo = ref(null)
const restoreDialogVisible = ref(false)
const restoreRunning = ref(false)
const restorePercent = ref(0)
const restoreMsg = ref('')
const switchDialogVisible = ref(false)
const switchTarget = ref('standby')
const switchForm = reactive({ root_password: '', force: false })

const canSwitch = computed(() => hasPerm('systemsetting_edit'))
const switchTitle = computed(() => (
  switchTarget.value === 'primary' ? '切换回原主库 201' : '切换到 NAS 备用库'
))
const switchWarning = computed(() => (
  switchTarget.value === 'primary'
    ? '将把应用切回 201，并把 NAS 设回只读。切换后请恢复最近备份，补齐 NAS 上产生的新数据。'
    : '此操作会把 NAS 从库提升为可写主库，并切换新老系统连接。请确认 201 已不可用或已停止写入。'
))
let pollTimer = null

const stopPoll = () => {
  if (pollTimer) clearInterval(pollTimer)
  pollTimer = null
}

const loadBackups = async () => {
  loading.value = true
  try {
    const data = await request.get('/backup/list/')
    backups.value = Array.isArray(data) ? data : []
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '读取备份列表失败')
  } finally {
    loading.value = false
  }
}

const loadInfo = async () => {
  infoLoading.value = true
  try {
    dbInfo.value = await request.get('/database/info/')
  } catch (e) {
    console.error(e)
  } finally {
    infoLoading.value = false
  }
}

const refreshAll = async () => {
  await Promise.all([loadBackups(), loadInfo()])
}

const doCreate = async () => {
  try {
    await ElMessageBox.confirm('确认创建数据库备份？此操作需要数分钟。', '提示', { type: 'warning' })
  } catch { return }
  creating.value = true
  try {
    const res = await request.post('/backup/create/')
    ElMessage.success(res.message || '备份创建成功')
    await refreshAll()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '备份失败')
  } finally {
    creating.value = false
  }
}

const startRestorePoll = (jobId, label) => {
  restoreDialogVisible.value = true
  restoreRunning.value = true
  restorePercent.value = 10
  restoreMsg.value = `正在后台恢复 ${label}，完成后将自动提示…`
  if (!jobId) {
    restoreRunning.value = false
    restorePercent.value = 100
    restoreMsg.value = '恢复任务未返回 job_id'
    return
  }
  let tries = 0
  const maxTries = 150
  stopPoll()
  pollTimer = setInterval(async () => {
    tries += 1
    if (tries > maxTries) {
      stopPoll()
      restoreRunning.value = false
      restorePercent.value = 100
      restoreMsg.value = '恢复耗时过长，已停止等待，请稍后刷新查看结果'
      return
    }
    try {
      const st = await request.get('/backup/restore/status/', { params: { job_id: jobId } })
      if (st.status === 'success') {
        stopPoll()
        restoreRunning.value = false
        restorePercent.value = 100
        restoreMsg.value = '恢复完成，已覆盖当前数据库'
        ElMessage.success('恢复成功')
      } else if (st.status === 'error') {
        stopPoll()
        restoreRunning.value = false
        restorePercent.value = 100
        restoreMsg.value = '恢复失败：' + (st.detail || '未知错误')
        ElMessage.error('恢复失败：' + (st.detail || '未知错误'))
      } else {
        restorePercent.value = Math.min(90, 30 + tries * 3)
      }
    } catch (e) {
      if (tries > 60) {
        stopPoll()
        restoreRunning.value = false
        restoreMsg.value = '无法获取恢复状态，请稍后重试'
      }
    }
  }, 2000)
}

const doRestore = async (row) => {
  try {
    await ElMessageBox.confirm(`确认从「${row.name}」恢复数据库？\n当前所有数据将被覆盖，请谨慎操作！`, '严重警告', {
      type: 'error', confirmButtonText: '确认恢复', cancelButtonText: '取消',
      distinguishCancelAndClose: true,
    })
  } catch { return }
  restoring.value = row.name
  try {
    const res = await request.post('/backup/restore/', { name: row.name })
    startRestorePoll(res.job_id, row.name)
  } catch (e) {
    restoreDialogVisible.value = true
    restoreRunning.value = false
    restorePercent.value = 100
    restoreMsg.value = '恢复启动失败：' + (e?.response?.data?.detail || '未知错误')
    ElMessage.error('恢复启动失败')
  } finally {
    restoring.value = null
  }
}

const restoreLatest = async () => {
  if (!dbInfo.value?.latest_backup) return
  const name = dbInfo.value.latest_backup.name
  try {
    await ElMessageBox.confirm(`确认恢复最近一次备份「${name}」？\n当前数据库将被覆盖。`, '恢复最近备份', {
      type: 'error', confirmButtonText: '确认恢复', cancelButtonText: '取消',
    })
  } catch { return }
  restoringLatest.value = true
  try {
    const res = await request.post('/backup/restore/latest/')
    startRestorePoll(res.job_id, res.name || name)
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '恢复最近备份失败')
  } finally {
    restoringLatest.value = false
  }
}

const doDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除备份「${row.name}」？`, '提示', { type: 'warning' })
  } catch { return }
  deleting.value = row.name
  try {
    await request.delete('/backup/delete/', { data: { name: row.name } })
    ElMessage.success('已删除')
    await refreshAll()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '删除失败')
  } finally {
    deleting.value = null
  }
}

const testTarget = async (target) => {
  testing.value = target
  try {
    const res = await request.post('/database/test/', { target })
    const label = target === 'nas' ? 'NAS 数据库' : target === 'primary' ? '原主库 201' : '当前库'
    ElMessage.success(`${label}连接正常：${res.host}:${res.port}，read_only=${res.read_only}`)
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '连接失败')
  } finally {
    testing.value = ''
  }
}

const openSwitchDialog = (target = 'standby') => {
  switchTarget.value = target
  switchForm.root_password = ''
  switchForm.force = false
  switchDialogVisible.value = true
}

const submitSwitch = async () => {
  if (!switchForm.root_password) {
    ElMessage.warning('请输入 NAS MySQL root 密码')
    return
  }
  const toPrimary = switchTarget.value === 'primary'
  try {
    await ElMessageBox.confirm(
      toPrimary
        ? '确认切回原主库 201，并把 NAS 设回只读？切换后请恢复最近备份。'
        : '确认把 NAS 从库提升为主库并切换新老系统？此操作不可自动回滚。',
      '最后确认',
      { type: 'error', confirmButtonText: '确认切换', cancelButtonText: '取消' },
    )
  } catch { return }
  switching.value = true
  try {
    const res = await request.post('/database/switch/', {
      target: switchTarget.value,
      root_password: switchForm.root_password,
      force: toPrimary ? false : switchForm.force,
    })
    switchDialogVisible.value = false
    switchForm.root_password = ''
    ElMessage.success(res.message || (toPrimary ? '已切回原主库 201' : '已切换到 NAS 数据库'))
    await refreshAll()
  } catch (e) {
    ElMessage.error(e?.response?.data?.detail || '切换失败')
  } finally {
    switching.value = false
  }
}

onMounted(refreshAll)
onUnmounted(stopPoll)
</script>

<style scoped>
.page-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.page-title { font-size: 16px; font-weight: 600; }
.toolbar { display: flex; align-items: center; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
.settings-actions { margin-top: 18px; }
.db-info { margin-top: 16px; }
.dialog-tip { margin-top: 14px; color: #606266; font-size: 13px; }
.alert-text { margin-top: 4px; font-size: 13px; line-height: 1.6; }
.switch-form { margin-top: 16px; }
.empty-tip { color: #909399; padding: 24px 0; text-align: center; font-size: 13px; }
code { background: #f5f7fa; padding: 1px 5px; border-radius: 3px; word-break: break-all; }
</style>
