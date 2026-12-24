<template>
  <div class="maintenance-page">
    <div class="deco-grid"></div>
    <div class="deco-glow deco-glow-1"></div>
    <div class="deco-glow deco-glow-2"></div>

    <main class="maintenance-card">
      <div class="icon-wrap">
        <el-icon :size="34"><Tools /></el-icon>
      </div>
      <p class="site-name">{{ settingStore.siteTitle }}</p>
      <h1>系统更新维护中</h1>
      <p class="description">开发者将在完成更新后尽快恢复服务</p>

      <div class="status-pill">
        <span class="status-dot"></span>
        维护进行中，请稍后再试
      </div>

      <el-button type="primary" class="refresh-btn" :icon="Refresh" @click="reload">
        刷新页面
      </el-button>

      <div class="footer-link">
        <router-link v-if="!loggedIn" to="/login">管理员登录</router-link>
        <button v-else-if="userStore.isAdmin" type="button" @click="router.replace('/')">
          返回系统
        </button>
        <button v-else type="button" @click="logout">退出登录</button>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Tools, Refresh } from '@element-plus/icons-vue'
import { useSystemSettingStore } from '../stores/systemSetting'
import { useUserStore } from '../stores/user'
import { hasValidToken } from '../utils/token'

const router = useRouter()
const settingStore = useSystemSettingStore()
const userStore = useUserStore()
const loggedIn = computed(() => hasValidToken())

const reload = () => window.location.reload()

const logout = () => {
  userStore.logout()
  router.replace('/login')
}

onMounted(() => {
  settingStore.loadPublicTitle()
})
</script>

<style scoped>
.maintenance-page,
.maintenance-page *,
.maintenance-page *::before,
.maintenance-page *::after { box-sizing: border-box; }

.maintenance-page {
  min-height: 100vh;
  min-height: 100dvh;
  position: relative;
  overflow: hidden;
  display: grid;
  place-items: center;
  padding: 24px;
  background:
    radial-gradient(circle at 50% 20%, rgba(0, 120, 224, 0.18), transparent 42%),
    linear-gradient(145deg, #071421 0%, #0b2238 55%, #0d2c47 100%);
  color: #eaf4ff;
}
.deco-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(96, 170, 255, 0.07) 1px, transparent 1px),
    linear-gradient(90deg, rgba(96, 170, 255, 0.07) 1px, transparent 1px);
  background-size: 52px 52px;
  mask-image: radial-gradient(circle at center, #000 10%, transparent 72%);
}
.deco-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(2px);
  pointer-events: none;
}
.deco-glow-1 {
  width: 420px;
  height: 420px;
  top: -180px;
  right: -120px;
  background: radial-gradient(circle, rgba(0, 132, 255, 0.22), transparent 68%);
}
.deco-glow-2 {
  width: 360px;
  height: 360px;
  bottom: -160px;
  left: -100px;
  background: radial-gradient(circle, rgba(0, 210, 190, 0.14), transparent 68%);
}
.maintenance-card {
  position: relative;
  z-index: 1;
  width: min(520px, 100%);
  padding: 48px 42px 34px;
  text-align: center;
  border: 1px solid rgba(121, 189, 255, 0.2);
  border-radius: 22px;
  background: rgba(7, 24, 40, 0.72);
  box-shadow: 0 24px 70px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255, 255, 255, 0.05);
  backdrop-filter: blur(18px);
}
.icon-wrap {
  width: 68px;
  height: 68px;
  margin: 0 auto 22px;
  display: grid;
  place-items: center;
  border-radius: 20px;
  color: #7cc4ff;
  background: linear-gradient(145deg, rgba(0, 120, 224, 0.22), rgba(0, 210, 190, 0.08));
  border: 1px solid rgba(108, 183, 255, 0.24);
  box-shadow: 0 0 28px rgba(0, 120, 224, 0.18);
}
.site-name {
  margin: 0 0 10px;
  color: rgba(188, 220, 255, 0.72);
  font-size: 12px;
  letter-spacing: 2px;
}
h1 {
  margin: 0;
  font-size: clamp(26px, 5vw, 34px);
  line-height: 1.25;
  letter-spacing: 2px;
  color: #f4f9ff;
}
.description {
  margin: 14px auto 0;
  max-width: 360px;
  color: rgba(210, 230, 250, 0.72);
  font-size: 15px;
  line-height: 1.8;
}
.status-pill {
  width: fit-content;
  margin: 24px auto 0;
  padding: 7px 14px;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border-radius: 999px;
  color: #9fd4ff;
  font-size: 12px;
  background: rgba(0, 120, 224, 0.12);
  border: 1px solid rgba(0, 150, 255, 0.2);
}
.status-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #37d6b2;
  box-shadow: 0 0 0 4px rgba(55, 214, 178, 0.12);
}
.refresh-btn {
  margin-top: 28px;
  min-width: 150px;
}
.footer-link {
  margin-top: 26px;
  font-size: 12px;
}
.footer-link a,
.footer-link button {
  color: rgba(182, 216, 250, 0.72);
  text-decoration: none;
  background: none;
  border: 0;
  padding: 4px 8px;
  cursor: pointer;
  font: inherit;
}
.footer-link a:hover,
.footer-link button:hover { color: #8fd0ff; }

@media (max-width: 520px) {
  .maintenance-card { padding: 36px 22px 28px; border-radius: 18px; }
  .description { font-size: 14px; }
}
</style>
