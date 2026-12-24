<template>
  <el-container class="layout">
    <el-header class="header">
      <div class="header-left">
        <button class="hamburger" @click="toggleMobileMenu" aria-label="菜单">
          <el-icon><Menu /></el-icon>
        </button>
        <div class="logo-wrap">
          <img src="/logo.png" class="logo" alt="洛阳科诺" />
          <div class="brand">
            <span class="title">洛阳科诺工业设备有限公司</span>
            <span class="title-sub">智能管理平台</span>
          </div>
        </div>
      </div>
      <div class="header-right">
        <AnnouncementBell />
        <el-button type="info" size="small" @click="goLegacy" class="btn-back">
          <el-icon><Switch /></el-icon>&nbsp;返回老版
        </el-button>
        <el-dropdown @command="handleCommand">
          <span class="user-info">
            <el-avatar :size="32" shape="square" :src="user?.avatar || undefined" class="avatar-blue">{{ initials }}</el-avatar>
            <span class="user-name">{{ user?.name || user?.username }}</span>
            <el-icon><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">我的资料</el-dropdown-item>
              <el-dropdown-item command="edit-profile">修改资料</el-dropdown-item>
              <el-dropdown-item command="password">修改密码</el-dropdown-item>
              <el-dropdown-item command="logout" divided>注销</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </el-header>
    <el-container>
      <el-aside width="224px" class="aside" :class="{ 'aside-mobile-open': mobileMenuOpen }">
        <div class="aside-scroll">
          <div class="menu-search">
            <el-input
              v-model="menuKeyword"
              placeholder="搜索栏目"
              size="small"
              clearable
              :prefix-icon="Search"
            />
          </div>
          <el-menu ref="menuRef" :default-active="$route.path" router class="menu" collapse-width="224"
            :unique-opened="!hasKeyword" @select="closeMobileMenu">
            <el-menu-item index="/" v-if="showHome">
              <el-icon><HomeFilled /></el-icon><span>首页</span>
            </el-menu-item>
            <template v-for="m in visibleMenus" :key="m.path">
              <el-sub-menu v-if="m.children" :index="subIndex(m)">
                <template #title>
                  <el-icon><component :is="m.icon" /></el-icon><span>{{ m.title }}</span>
                </template>
                <el-menu-item v-for="c in m.children" :key="c.path" :index="c.path">
                  <el-icon v-if="c.icon"><component :is="c.icon" /></el-icon><span>{{ c.title }}</span>
                </el-menu-item>
              </el-sub-menu>
              <el-menu-item v-else :index="m.path">
                <el-icon><component :is="m.icon" /></el-icon><span>{{ m.title }}</span>
              </el-menu-item>
            </template>
            <div v-if="!visibleMenus.length && !showHome" class="menu-empty">没有匹配的栏目</div>
          </el-menu>
        </div>
      </el-aside>
      <el-main class="main">
        <div class="main-inner">
          <router-view />
        </div>
      </el-main>
    </el-container>
    <div class="mobile-overlay" v-if="mobileMenuOpen" @click="closeMobileMenu"></div>
  </el-container>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../../stores/user'
import { legacyAppUrl } from '../../utils/legacyApp'
import {
  HomeFilled, ArrowDown, Switch, Menu, Search,
} from '@element-plus/icons-vue'
import AnnouncementBell from '../../components/AnnouncementBell.vue'
import {
  SIDEBAR_ITEMS, MENU_PERM as menuPerm, MENU_TITLE_ALIASES, applyMenuColumns,
} from '../../config/menu'
import { useMenuColumnsStore } from '../../stores/menuColumns'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const menuColumnsStore = useMenuColumnsStore()
const user = computed(() => userStore.user)
const mobileMenuOpen = ref(false)

const refreshAuthContext = () => {
  userStore.refreshContext().catch(() => { /* 网络异常时沿用当前菜单 */ })
  // 栏目管理可能在另一个标签页改过名称/顺序/可见性，聚焦时一起刷新侧边栏
  menuColumnsStore.load(true).catch(() => { /* 沿用当前栏目配置 */ })
}
onMounted(() => {
  window.addEventListener('focus', refreshAuthContext)
  menuColumnsStore.load().catch(() => { /* 配置接口异常时沿用静态菜单 */ })
})
onBeforeUnmount(() => window.removeEventListener('focus', refreshAuthContext))

const toggleMobileMenu = () => { mobileMenuOpen.value = !mobileMenuOpen.value }
const closeMobileMenu = () => { mobileMenuOpen.value = false }



const allowedTitles = computed(() => {
  const s = new Set()
  const menus = userStore.menus?.length ? userStore.menus : (user.value?.menus || [])
  menus.forEach(m => {
    const t = typeof m === 'string' ? m : m?.title || m?.url
    if (t) s.add(t)
  })
  return s
})

const menuKeyword = ref('')
const hasKeyword = computed(() => menuKeyword.value.trim().length > 0)

// 父级 path 是 group:xxx，不参与路由；el-sub-menu 的 index 加前缀区分层级
const subIndex = (m) => 'sub:' + m.path

const menuAllowed = (m) => {
  // 管理员始终拥有全部权限和菜单；不依赖登录时缓存的旧 user_menus，
  // 否则新增栏目后管理员可能要先退出重登才能看到。
  if (userStore.isAdmin) return true
  // 1) 权限码校验（后端已按角色权限过滤）
  const required = menuPerm[m.path]
  if (required && !(userStore.hasPerm(required[0]) || required.some(c => userStore.hasPerm(c)))) {
    return false
  }
  // 2) 菜单栏目校验：角色勾选集合非空时，必须包含该菜单标题
  const titles = allowedTitles.value
  if (titles.size > 0) {
    const aliases = MENU_TITLE_ALIASES[m.path]
    return aliases ? aliases.some(title => titles.has(title)) : titles.has(m.title)
  }
  return true
}

// 权限过滤与关键词过滤分两层：搜索只缩小展示范围，不能影响权限判断结果。
// 分组菜单的父级不参与权限判断——只有「操作日志」权限的用户也应该能进入该分组，
// 所以逐个子项校验，全部不可见时才隐藏整个分组。
const filterMenu = (m) => {
  if (!m.children) return menuAllowed(m) ? m : null
  const children = m.children.filter(c => menuAllowed({ title: c.menuTitle || c.title, path: c.path }))
  return children.length ? { ...m, children } : null
}

const sidebarItems = computed(() => applyMenuColumns(SIDEBAR_ITEMS, menuColumnsStore.rows))
const permittedMenus = computed(() => sidebarItems.value.map(filterMenu).filter(Boolean))

const visibleMenus = computed(() => {
  const kw = menuKeyword.value.trim().toLowerCase()
  if (!kw) return permittedMenus.value
  const out = []
  for (const m of permittedMenus.value) {
    if (!m.children) {
      if (m.title.toLowerCase().includes(kw)) out.push(m)
      continue
    }
    const children = m.children.filter(c => c.title.toLowerCase().includes(kw))
    if (children.length) out.push({ ...m, children })
    else if (m.title.toLowerCase().includes(kw)) out.push(m)
  }
  return out
})

// 进入分组内的页面时自动展开该分组，否则当前页在收起的分组里看不到选中态。
// el-menu 的 default-openeds 只在初始化时读一次，路由切换不会重读，
// 所以改用其暴露的 open() 主动展开。
const menuRef = ref(null)
const groupOf = (p) => sidebarItems.value.find(
  m => m.children && m.children.some(c => p === c.path || p.startsWith(c.path + '/')))

const openGroup = (m) => nextTick(() => menuRef.value?.open(subIndex(m)))

watch(() => route.path, () => {
  const m = groupOf(route.path)
  if (m) openGroup(m)
}, { immediate: true })

// 搜索时把命中的分组全部展开，否则用户输完关键词还要再点一次才能看到结果
watch(visibleMenus, (list) => {
  if (!hasKeyword.value) return
  list.filter(m => m.children).forEach(openGroup)
})

// 「首页」不是 SIDEBAR_ITEMS 成员，搜索时按同一规则决定是否显示
const showHome = computed(() => {
  const kw = menuKeyword.value.trim().toLowerCase()
  return !kw || '首页'.includes(kw)
})

const initials = computed(() => {
  const name = user.value?.name || user.value?.username || 'U'
  return name.charAt(0).toUpperCase()
})

const goLegacy = () => { window.location.href = legacyAppUrl }
const handleCommand = (cmd) => {
  if (cmd === 'logout') { userStore.logout(); router.push('/login') }
  else if (cmd === 'profile') { router.push('/user/me') }
  else if (cmd === 'edit-profile') { router.push('/user/profile/edit') }
  else if (cmd === 'password') { router.push('/user/profile/password') }
}
</script>

<style scoped>
/* ── 整体布局：占满视口高度 ── */
.layout {
  height: 100vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: var(--bg-body);
}

/* ── 顶部导航栏：NAURA 深海军蓝渐变 + 底部光带 ── */
.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 22px 0 16px;
  height: 66px;
  flex-shrink: 0;
  background: linear-gradient(120deg, var(--navy-900) 0%, var(--navy-800) 55%, #0a3f78 100%);
  box-shadow: 0 1px 3px rgba(15,40,70,0.16), 0 4px 20px rgba(0,31,63,0.10);
  position: relative;
  z-index: 100;
}
.header::after {
  content: '';
  position: absolute;
  bottom: -1px;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--navy-400), transparent);
  opacity: 0.55;
  box-shadow: 0 0 12px rgba(0,120,224,0.35);
}
.header-left { display: flex; align-items: center; height: 100%; }

/* 汉堡菜单按钮：桌面端隐藏，手机端显示 */
.hamburger {
  display: none;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  border: none;
  background: rgba(255,255,255,0.08);
  border-radius: var(--radius-md);
  color: #ffffff;
  cursor: pointer;
  margin-right: 6px;
  flex-shrink: 0;
}
.hamburger:hover { background: rgba(255,255,255,0.18); }

/* ── 左上角 Logo 区：深蓝顶栏上以白色呈现品牌图形 ── */
.logo-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 100%;
  padding: 0 18px 0 6px;
  transition: transform .2s ease;
}
.logo-wrap:hover { transform: translateY(-1px); }
.logo {
  height: 50px;
  width: auto;
  max-width: 190px;
  object-fit: contain;
  /* 把深蓝/青蓝 logo 转成纯白，与深蓝顶栏形成高对比 */
  filter: brightness(0) invert(1);
  display: block;
}
.brand {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 2px;
  line-height: 1.15;
  padding-left: 14px;
  border-left: 1px solid rgba(0,120,224,0.3);
}
.title {
  font-family: 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', Arial, sans-serif;
  font-size: 20px;
  font-weight: 800;
  color: #ffffff;
  letter-spacing: 2px;
  text-shadow: 0 0 22px rgba(0,120,224,0.55);
  white-space: nowrap;
}
.title-sub {
  font-size: 12px;
  font-weight: 700;
  color: var(--navy-200);
  letter-spacing: 5px;
  white-space: nowrap;
}
.header-right { display: flex; align-items: center; gap: 14px; }

/* ── 「返回老版」按钮：霓虹蓝渐变胶囊，深蓝顶栏上醒目 ── */
.btn-back {
  background: linear-gradient(135deg, var(--navy-500), var(--navy-700)) !important;
  border: 1px solid rgba(0,120,224,0.7) !important;
  color: #ffffff !important;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 2px;
  border-radius: var(--radius-md) !important;
  padding: 6px 16px !important;
  height: auto !important;
  box-shadow: 0 0 18px rgba(0,120,224,0.45) !important;
  transition: all .25s;
}
.btn-back:hover {
  transform: translateY(-1px);
  box-shadow: 0 0 28px rgba(0,120,224,0.7) !important;
  background: linear-gradient(135deg, var(--navy-400), var(--navy-600)) !important;
}

/* ── 用户信息：白字，避免深色文字在深蓝顶栏上看不见 ── */
.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: #ffffff;
  padding: 4px 8px;
  border-radius: var(--radius-md);
  transition: background .2s;
}
.user-info:hover { background: rgba(255,255,255,0.08); }
.user-name { font-size: 13px; color: #ffffff; font-weight: 500; }
.avatar-blue {
  background: linear-gradient(135deg, #ffffff, var(--navy-200)) !important;
  font-weight: 600;
  font-size: 13px;
  color: var(--navy-800);
  box-shadow: 0 0 14px rgba(255,255,255,0.4);
}

/* ── 主体容器：左右布局，高100% ── */
.layout > .el-container {
  flex: 1;
  overflow: hidden;
}

/* ── 左侧边栏：纯白底 + 深蓝菜单 ── */
.aside {
  background: linear-gradient(180deg, #ffffff 0%, #fbfcfe 100%);
  border-right: 1px solid var(--border);
  overflow-y: auto;
  overflow-x: hidden;
  flex-shrink: 0;
  box-shadow: 1px 0 12px rgba(15,40,70,0.03);
}
.aside::-webkit-scrollbar { width: 4px; }
.aside::-webkit-scrollbar-track { background: transparent; }
.aside::-webkit-scrollbar-thumb { background: rgba(0,120,224,0.25); border-radius: 2px; }

.aside-scroll { padding: 8px 0; }

/* 栏目搜索：固定在菜单上方，输入即过滤，无需回车 */
.menu-search { padding: 0 10px 10px; }
.menu-search :deep(.el-input__wrapper) { padding: 4px 11px; }
.menu-search :deep(.el-input__inner) { height: 30px; line-height: 30px; font-size: 13px; }
.menu-search :deep(.el-input__prefix) { font-size: 14px; }
.menu-empty { padding: 18px 12px; text-align: center; color: var(--text-dim); font-size: 12.5px; }

.menu { border-right: none; background: transparent !important; }
.menu .el-menu-item {
  height: 42px;
  line-height: 42px;
  margin: 3px 10px;
  border-radius: var(--radius-md);
  color: var(--text-sub) !important;
  font-size: 13.5px;
  transition: all var(--dur) var(--ease);
}
.menu .el-menu-item:hover {
  background: var(--navy-50) !important;
  color: var(--navy-600) !important;
}
.menu .el-menu-item.is-active {
  background: linear-gradient(90deg, rgba(0,120,224,0.10), rgba(0,120,224,0.02)) !important;
  color: var(--navy-700) !important;
  font-weight: 600;
  box-shadow: inset 3px 0 0 var(--navy-500);
}
.menu .el-menu-item .el-icon { color: var(--text-dim); font-size: 16px; transition: color var(--dur) var(--ease); }
.menu .el-menu-item:hover .el-icon { color: var(--navy-500); }
.menu .el-menu-item.is-active .el-icon { color: var(--navy-600); }

/* ── 二级菜单：父级标题与 el-menu-item 同高，子项缩进并降低视觉权重 ── */
.menu :deep(.el-sub-menu__title) {
  height: 42px;
  line-height: 42px;
  margin: 3px 10px;
  border-radius: var(--radius-md);
  color: var(--text-sub) !important;
  font-size: 13.5px;
  transition: all var(--dur) var(--ease);
}
.menu :deep(.el-sub-menu__title:hover) {
  background: var(--navy-50) !important;
  color: var(--navy-600) !important;
}
.menu :deep(.el-sub-menu__title .el-icon) {
  color: var(--text-dim);
  font-size: 16px;
  transition: color var(--dur) var(--ease);
}
.menu :deep(.el-sub-menu__title:hover .el-icon) { color: var(--navy-500); }
/* 分组内有当前页时，父级标题也高亮，便于定位 */
.menu :deep(.el-sub-menu.is-active > .el-sub-menu__title) {
  color: var(--navy-700) !important;
  font-weight: 600;
}
.menu :deep(.el-sub-menu.is-active > .el-sub-menu__title .el-icon) { color: var(--navy-600); }
.menu :deep(.el-sub-menu .el-menu-item) {
  min-width: 0;
  padding-left: 46px !important;
  font-size: 13px;
  height: 38px;
  line-height: 38px;
}
/* 子项带图标后需要额外的左内边距，图标与文字间距保持一致 */
.menu :deep(.el-sub-menu .el-menu-item .el-icon) {
  margin-right: 6px;
  font-size: 14px;
  width: 14px;
}

/* ── 右侧主内容区：可滚动 ── */
.main {
  background: var(--bg-body);
  overflow-y: auto;
  overflow-x: hidden;
  padding: 0 !important;
  flex: 1;
  font-size: 12px;
  color: var(--text-main);
  line-height: 1.5;
}
.main :deep(.el-card), .main :deep(.el-table), .main :deep(.el-form),
.main :deep(.el-button), .main :deep(.el-input__inner), .main :deep(.el-pagination),
.main :deep(.el-descriptions), .main :deep(.el-tag), .main :deep(.el-statistic) {
  font-size: 12px;
}
.main::-webkit-scrollbar { width: 6px; }
.main::-webkit-scrollbar-track { background: transparent; }
.main::-webkit-scrollbar-thumb { background: rgba(0,120,224,0.25); border-radius: 3px; }
.main::-webkit-scrollbar-thumb:hover { background: rgba(0,120,224,0.45); }

.main-inner {
  padding: 24px 28px 32px;
  min-height: 100%;
  font-size: inherit;
}

/* ── 窄屏适配：Logo 区随视口适当收小，避免拥挤 ── */
@media (max-width: 900px) {
  .header { height: 64px; padding: 0 12px; }
  .logo-wrap { padding: 0 10px 0 2px; gap: 8px; }
  .logo { height: 40px; max-width: 150px; padding: 4px 8px; }
  .brand { padding-left: 8px; }
  .title { font-size: 16px; letter-spacing: 0.5px; }
  .title-sub { font-size: 11px; letter-spacing: 2px; }
}

/* ── 手机端（≤768px）：汉堡菜单 + 抽屉式侧边栏 ── */
@media (max-width: 768px) {
  .layout { display: flex; flex-direction: column; height: 100vh; }

  .header {
    height: 56px;
    padding: 0 10px;
    flex-shrink: 0;
  }
  .hamburger {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    border: none;
    background: rgba(255,255,255,0.08);
    border-radius: var(--radius-md);
    color: #ffffff;
    cursor: pointer;
    margin-right: 6px;
    flex-shrink: 0;
  }
  .hamburger:hover { background: rgba(255,255,0.18); }

  .logo-wrap { padding: 0 6px 0 0; gap: 6px; }
  .logo { height: 34px; max-width: 120px; padding: 0; }
  .brand { padding-left: 6px; }
  .title { font-size: 14px; letter-spacing: 0.5px; }
  .title-sub { font-size: 10px; letter-spacing: 1px; }

  .header-right { gap: 8px; }
  .user-name { display: none; }
  .avatar-blue { width: 30px; height: 30px; font-size: 12px; }
  .btn-back { font-size: 11px; padding: 4px 10px !important; }

  /* 侧边栏在手机端默认隐藏，仅在汉堡点击后滑入 */
  .aside {
    position: fixed;
    top: 0;
    left: 0;
    bottom: 0;
    width: 240px;
    z-index: 2000;
    transform: translateX(-100%);
    transition: transform .28s ease;
    box-shadow: 0 0 0 1px rgba(0,0,0,0.1), 0 8px 32px rgba(0,0,0,0.3);
  }
  .aside.aside-mobile-open { transform: translateX(0); }

  .mobile-overlay {
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.45);
    z-index: 1999;
    backdrop-filter: blur(2px);
  }

  .main { padding: 0 !important; }
  .main-inner { padding: 12px 14px 16px; }

  .menu .el-menu-item { height: 40px; line-height: 40px; font-size: 13px; margin: 2px 6px; }
  .menu .el-menu-item .el-icon { font-size: 15px; }
}
</style>
