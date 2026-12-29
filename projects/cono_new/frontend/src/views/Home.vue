<template>
  <div class="home-page">
    <!-- 欢迎横幅 -->
    <div class="home-hero">
      <div class="hero-glow glow-1"></div>
      <div class="hero-glow glow-2"></div>
      <span class="hero-label"><el-icon><Monitor /></el-icon>业务工作台</span>
      <h3>欢迎回来，{{ user?.name || user?.username }}</h3>
      <p class="hero-sub">今天是 {{ todayText }} · {{ heroSub }}</p>
      <div class="hero-actions">
        <el-button v-if="canSee('contract')" type="primary" @click="router.push('/contract')" class="btn-cyber">
          <el-icon><Document /></el-icon>&nbsp;合同管理
        </el-button>
        <el-button v-if="canSee('collection')" type="primary" @click="router.push('/collection')" class="btn-cyber">
          <el-icon><Money /></el-icon>&nbsp;回款登记
        </el-button>
        <el-button v-if="canSee('plan')" type="primary" @click="router.push('/plan')" class="btn-cyber">
          <el-icon><Calendar /></el-icon>&nbsp;生产计划
        </el-button>
        <a v-if="hasAnalysis" class="hero-link" href="#analysis">查看趋势分析 <span>→</span></a>
      </div>
    </div>

    <div class="home-anchor-nav">
      <a v-if="hasOverview" href="#overview"><el-icon><Briefcase /></el-icon>经营概览</a>
      <a v-if="hasAnalysis" href="#analysis"><el-icon><TrendCharts /></el-icon>趋势分析</a>
      <a href="#columns"><el-icon><Grid /></el-icon>全站栏目</a>
      <a href="#activity"><el-icon><List /></el-icon>业务动态</a>
    </div>

    <div class="section-title" id="overview" v-if="hasOverview">
      <h4><el-icon><Briefcase /></el-icon>经营概览</h4>
      <span class="section-hint">关键经营指标</span>
    </div>

    <!-- 指标卡片 -->
    <div class="metric-grid" v-if="hasOverview">
      <div class="home-card" v-for="(item, i) in metricCards" :key="i" :class="'color-' + i">
        <div class="card-accent"></div>
        <div class="card-body">
          <div class="metric-label">
            <el-icon :class="'icon-' + i"><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </div>
          <div class="metric-value">{{ item.formatted }}</div>
          <div class="metric-note" :class="item.noteClass">{{ item.note }}</div>
        </div>
      </div>
    </div>

    <!-- 图表 -->
    <div class="section-title" id="analysis" v-if="hasAnalysis">
      <h4><el-icon><TrendCharts /></el-icon>经营分析</h4>
      <span class="section-hint">合同、客户、回款与生产</span>
    </div>
    <div class="chart-grid" v-if="hasAnalysis">
      <div class="panel chart-span-2" v-if="canSee('chart')">
        <div class="panel-heading">
          <el-icon><TrendCharts /></el-icon>
          <span>企业年度业绩</span>
          <span class="panel-hint">2013–{{ charts.year_labels?.at(-1) || '' }}</span>
        </div>
        <div class="panel-body">
          <BaseChart :option="yearChartOption" height="300px" />
        </div>
      </div>
      <div class="panel" v-if="canSee('chart')">
        <div class="panel-heading">
          <el-icon><PieChart /></el-icon>
          <span>客户销售占比</span>
          <span class="panel-hint">本年度 TOP5</span>
        </div>
        <div class="panel-body">
          <BaseChart :option="pieChartOption" height="300px" />
        </div>
      </div>
      <div
        class="chart-pair"
        v-if="showFinanceChart || showAssemblyChart"
        :class="{ 'is-single': !(showFinanceChart && showAssemblyChart) }"
      >
        <div class="panel" v-if="showFinanceChart">
          <div class="panel-heading">
            <el-icon><Money /></el-icon>
            <span>近12个月回款与开票</span>
            <span class="panel-hint">月度趋势</span>
          </div>
          <div class="panel-body">
            <BaseChart :option="financeChartOption" height="300px" />
          </div>
        </div>
        <div class="panel" v-if="showAssemblyChart">
          <div class="panel-heading">
            <el-icon><Monitor /></el-icon>
            <span>电源装配趋势</span>
            <span class="panel-hint">2013–{{ charts.assembly_labels?.at(-1) || '' }}</span>
          </div>
          <div class="panel-body">
            <BaseChart :option="assemblyChartOption" height="300px" />
          </div>
        </div>
      </div>
    </div>

    <!-- 全站栏目 -->
    <div class="section-title" id="columns">
      <h4><el-icon><Grid /></el-icon>全站栏目</h4>
      <span class="section-hint">共 {{ menuCount }} 个入口</span>
    </div>
    <div class="menu-group-grid" v-if="menuGroups.length">
      <section
        class="menu-group-card"
        v-for="(group, gi) in menuGroups"
        :key="group.path"
        :class="'tone-' + (gi % 6)"
      >
        <div class="menu-group-head">
          <span class="menu-group-icon"><el-icon><component :is="group.icon" /></el-icon></span>
          <span class="menu-group-title">{{ group.title }}</span>
          <span class="menu-group-count">{{ group.children.length }} 项</span>
        </div>
        <div class="menu-group-links">
          <router-link
            v-for="item in group.children"
            :key="item.path"
            :to="item.path"
            class="menu-chip"
            :title="item.title"
          >
            <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
            <span class="menu-chip-text">{{ item.title }}</span>
          </router-link>
        </div>
      </section>
    </div>
    <div class="panel" v-else>
      <div class="empty">暂无可显示的栏目入口</div>
    </div>

    <!-- 业务动态：时间线 + 交期/售后侧栏 -->
    <div class="section-title" id="activity">
      <h4><el-icon><List /></el-icon>业务动态</h4>
      <span class="section-hint">按时间汇总合同、回款、生产、发货与售后</span>
    </div>

    <div class="activity-shell" v-if="activityItems.length || planRadar.length || serviceAlerts.length">
      <div class="activity-summary">
        <div class="activity-stat">
          <span class="stat-icon"><el-icon><Calendar /></el-icon></span>
          <div class="stat-copy"><strong>{{ activityStats.today }}</strong><span>今日新增</span></div>
          <small>条动态</small>
        </div>
        <div class="activity-stat">
          <span class="stat-icon green"><el-icon><TrendCharts /></el-icon></span>
          <div class="stat-copy"><strong>{{ activityStats.week }}</strong><span>近 7 天</span></div>
          <small>条动态</small>
        </div>
        <div class="activity-stat">
          <span class="stat-icon violet"><el-icon><Grid /></el-icon></span>
          <div class="stat-copy"><strong>{{ activityStats.modules }}</strong><span>覆盖模块</span></div>
          <small>个业务域</small>
        </div>
        <div
          class="activity-stat"
          :class="{ 'is-clickable': activityStats.attention > 0, 'is-active': activityFilter === 'attention' }"
          @click="activityStats.attention > 0 && setActivityFilter('attention')"
        >
          <span class="stat-icon alert"><el-icon><Warning /></el-icon></span>
          <div class="stat-copy"><strong>{{ activityStats.attention }}</strong><span>待关注</span></div>
          <small>条动态</small>
        </div>
      </div>

      <div class="activity-layout">
        <div class="panel activity-feed">
          <div class="activity-toolbar">
            <div class="activity-filters">
              <button
                v-for="filter in activityFilterOptions"
                :key="filter.key"
                type="button"
                :class="{ 'is-active': activityFilter === filter.key }"
                @click="setActivityFilter(filter.key)"
              >
                {{ filter.label }}<em>{{ filter.count }}</em>
              </button>
            </div>
            <span class="activity-feed-count">共 {{ filteredActivityItems.length }} 条</span>
          </div>

          <div class="activity-timeline" v-if="activityGroups.length">
            <section v-for="group in activityGroups" :key="group.key" class="activity-day">
              <div class="activity-day-head">
                <span class="day-label">{{ group.label }}</span>
                <span class="day-count">{{ group.items.length }} 条</span>
              </div>
              <div class="activity-day-list">
                <article
                  v-for="item in group.items"
                  :key="item.id"
                  class="activity-item"
                  :class="'act-tone-' + item.tone"
                >
                  <span class="activity-time">{{ item.timeLabel }}</span>
                  <span class="activity-axis"><i class="activity-dot"></i></span>
                  <router-link :to="item.to" class="activity-card">
                    <span class="activity-icon"><el-icon><component :is="item.icon" /></el-icon></span>
                    <span class="activity-main">
                      <span class="activity-line">
                        <span class="activity-type">{{ item.type }}</span>
                        <span v-if="item.attention" class="activity-alert">{{ item.attentionReason }}</span>
                        <span v-if="item.status" class="status-pill" :class="item.statusTone">{{ item.status }}</span>
                      </span>
                      <span class="activity-title">{{ item.title }}</span>
                      <span class="activity-sub" v-if="item.subtitle">{{ item.subtitle }}</span>
                      <span class="activity-meta" v-if="item.meta.length">
                        <span v-for="(text, index) in item.meta" :key="index">{{ text }}</span>
                      </span>
                    </span>
                    <span class="activity-side">
                      <span v-if="item.amount !== null" class="activity-amount">¥{{ fmt(item.amount) }}</span>
                      <span v-if="item.amountLabel" class="activity-amount-label">{{ item.amountLabel }}</span>
                      <span class="activity-arrow">›</span>
                    </span>
                  </router-link>
                </article>
              </div>
            </section>
            <button
              v-if="filteredActivityItems.length > activityLimit"
              type="button"
              class="activity-more"
              @click="activityLimit += 12"
            >
              显示更多动态 <span>+{{ Math.min(12, filteredActivityItems.length - activityLimit) }}</span>
            </button>
          </div>

          <div class="activity-empty" v-else>
            <el-icon><List /></el-icon>
            <strong>{{ activityFilter === 'attention' ? '暂无待关注动态' : '当前筛选下暂无动态' }}</strong>
            <span>换个分类看看，或稍后再来。</span>
          </div>
        </div>

        <aside class="activity-sidebar">
          <section class="insight-card">
            <div class="insight-head">
              <span class="insight-icon"><el-icon><Calendar /></el-icon></span>
              <div class="insight-copy"><strong>交期雷达</strong><small>未完工计划按交期排序</small></div>
              <span class="insight-count">{{ planRadar.length }}</span>
            </div>
            <div class="plan-list" v-if="planRadar.length">
              <router-link
                v-for="plan in planRadar"
                :key="plan.id"
                to="/plan"
                class="plan-row"
                :class="{ 'is-overdue': plan.isOverdue }"
              >
                <span class="plan-date"><strong>{{ plan.day }}</strong><small>{{ plan.month }}</small></span>
                <span class="plan-main">
                  <span class="plan-title">{{ plan.contract_number }}</span>
                  <span class="plan-sub">{{ plan.productcategory_name }} · {{ plan.product_model }}</span>
                  <span class="plan-status">{{ plan.completed_status_display }}</span>
                </span>
                <span class="plan-badge" :class="plan.tone">{{ plan.dueLabel }}</span>
              </router-link>
            </div>
            <div class="insight-empty" v-else>暂无待完工计划</div>
            <router-link to="/plan" class="insight-more">查看全部生产计划 <span>›</span></router-link>
          </section>

          <section class="insight-card" v-if="serviceAlerts.length">
            <div class="insight-head">
              <span class="insight-icon warn"><el-icon><Bell /></el-icon></span>
              <div class="insight-copy"><strong>售后提醒</strong><small>正在维修的售后单</small></div>
              <span class="insight-count">{{ serviceAlerts.length }}</span>
            </div>
            <div class="alert-list">
              <router-link v-for="alert in serviceAlerts" :key="alert.id" to="/service" class="alert-row">
                <span class="alert-dot"></span>
                <span class="alert-main">
                  <span class="alert-title">{{ alert.customer_name }}</span>
                  <span class="alert-sub">{{ alert.service_number }} · {{ alert.product_model || '—' }}</span>
                </span>
                <span class="alert-badge">{{ alert.warranty_end_display }}</span>
              </router-link>
            </div>
            <router-link to="/service" class="insight-more">查看全部售后服务 <span>›</span></router-link>
          </section>

          <section class="insight-card" v-if="moduleStats.length">
            <div class="insight-head">
              <span class="insight-icon"><el-icon><PieChart /></el-icon></span>
              <div class="insight-copy"><strong>动态构成</strong><small>本次加载的模块分布</small></div>
            </div>
            <div class="mix-list">
              <div v-for="item in moduleStats" :key="item.key" class="mix-row" :class="'act-tone-' + item.tone">
                <span class="mix-dot"></span>
                <span class="mix-label">{{ item.label }}</span>
                <span class="mix-bar"><i :style="{ width: item.percent + '%' }"></i></span>
                <span class="mix-count">{{ item.count }}</span>
              </div>
            </div>
          </section>
        </aside>
      </div>
    </div>
    <div class="panel" v-else>
      <div class="empty">暂无可显示的业务动态</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import request from '../api/request'
import BaseChart from '../components/BaseChart.vue'
import { pickColors } from '../components/chartColors'
import {
  Monitor, Document, Money, Calendar, Briefcase, TrendCharts, List, User,
  PieChart, Grid, PhoneFilled, RefreshLeft, Setting, Van, Postcard, Upload,
  Warning, Bell,
} from '@element-plus/icons-vue'
import {
  SIDEBAR_ITEMS, MENU_PERM, MENU_TITLE_ALIASES, applyMenuColumns,
} from '../config/menu'
import { useMenuColumnsStore } from '../stores/menuColumns'

const router = useRouter()
const userStore = useUserStore()
const menuColumnsStore = useMenuColumnsStore()
const user = computed(() => userStore.user)

const todayText = ref('')
const metrics = ref({})
const recentContracts = ref([])
const recentQuotations = ref([])
const recentTasks = ref([])
const recentShippingDocs = ref([])
const recentProjectDocuments = ref([])
const upcomingPlans = ref([])
const recentCollections = ref([])
const recentInvoices = ref([])
const recentServices = ref([])
const recentServiceDetails = ref([])
const recentReturnProducts = ref([])
const recentFlowOuts = ref([])
const recentFlowReturns = ref([])
const charts = ref({
  year_labels: [], year_values: [], pie_labels: [], pie_values: [],
  assembly_labels: [], assembly_values: [], assembly_plan_from_year: 2023,
  monthly_labels: [], monthly_collection_values: [], monthly_invoice_values: [],
})
const visible = ref({})
const activityFilter = ref('all')
const activityLimit = ref(12)

// 无权限的模块既不显示卡片也不显示表格，与后端门控保持一致
const canSee = (key) => visible.value[key] !== false
const hasOverview = computed(() => (
  ['contract', 'quotation', 'collection', 'invoice', 'plan', 'customer']
    .some(key => canSee(key))
))
const hasAnalysis = computed(() => (
  ['chart', 'plan', 'collection', 'invoice'].some(key => canSee(key))
))
const showFinanceChart = computed(() => canSee('collection') || canSee('invoice'))
const showAssemblyChart = computed(() => canSee('plan'))

const allowedTitles = computed(() => {
  const titles = new Set()
  const menus = userStore.menus?.length ? userStore.menus : (user.value?.menus || [])
  menus.forEach((menu) => {
    const title = typeof menu === 'string' ? menu : menu?.title || menu?.url
    if (title) titles.add(title)
  })
  return titles
})

const menuAllowed = (menu) => {
  if (userStore.isAdmin) return true
  const required = MENU_PERM[menu.path]
  if (required && !required.some(code => userStore.hasPerm(code))) return false
  const titles = allowedTitles.value
  if (!titles.size) return true
  const aliases = MENU_TITLE_ALIASES[menu.path]
  return aliases ? aliases.some(title => titles.has(title)) : titles.has(menu.title)
}

const filterMenu = (menu) => {
  if (!menu.children) return menuAllowed(menu) ? menu : null
  const children = menu.children.filter(child => menuAllowed({
    title: child.menuTitle || child.title,
    path: child.path,
  }))
  return children.length ? { ...menu, children } : null
}

const menuGroups = computed(() => applyMenuColumns(
  SIDEBAR_ITEMS, menuColumnsStore.rows,
).map(filterMenu).filter(Boolean))

const menuCount = computed(() => menuGroups.value.reduce(
  (total, group) => total + (group.children?.length || 0), 0,
))

const heroSub = computed(() => {
  const names = [
    ['contract', '合同'], ['quotation', '报价'], ['collection', '回款'],
    ['invoice', '发票'], ['plan', '生产计划'], ['task', '派任务单'],
    ['project_file', '项目资料'], ['shipping_docs', '发货资料'],
    ['delivery', '发货'],
  ].filter(([k]) => canSee(k)).map(([, n]) => n)
  return names.length ? `${names.join('、')}数据已实时汇总` : '暂无业务数据权限，请联系管理员'
})

const fmt = (v) => Number(v || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

const metricCards = computed(() => {
  const cards = []
  if (canSee('contract')) cards.push({ label: '本年度合同', formatted: '¥' + fmt(metrics.value.year_contract_amount), note: metrics.value.year_contract_count + ' 份', icon: Document })
  if (canSee('collection')) cards.push({ label: '本季度回款', formatted: '¥' + fmt(metrics.value.quarter_collection_amount), note: metrics.value.quarter_collection_count + ' 笔记录', icon: TrendCharts })
  if (canSee('invoice')) cards.push({ label: '本月发票', formatted: '¥' + fmt(metrics.value.month_invoice_amount), note: metrics.value.month_invoice_count + ' 张登记', icon: List })
  if (canSee('plan')) {
    // 逾期数单独提示：待完工里最该被看见的是已经拖过交货日的那批
    const overdue = metrics.value.overdue_plans || 0
    cards.push({
      label: '待完工计划',
      formatted: (metrics.value.pending_plans || 0) + ' 条',
      note: overdue ? `${overdue} 条已逾期` : '全部在交期内',
      noteClass: overdue ? 'note-danger' : '',
      icon: Calendar,
    })
  }
  if (canSee('delivery')) cards.push({ label: '本月发货', formatted: metrics.value.month_delivery_qty + ' 件', note: metrics.value.month_delivery_count + ' 笔发货', icon: Money })
  if (canSee('customer')) cards.push({ label: '客户总数', formatted: (metrics.value.customer_count || 0) + ' 个', note: '在册客户', icon: User })
  return cards.map((c, i) => ({ ...c, color: i }))
})

const ACTIVITY_MODULE_META = {
  contract: { label: '合同', tone: 'blue', icon: Document },
  quotation: { label: '报价', tone: 'violet', icon: Document },
  collection: { label: '回款', tone: 'green', icon: Money },
  invoice: { label: '发票', tone: 'amber', icon: List },
  task: { label: '任务', tone: 'indigo', icon: Postcard },
  shipping_docs: { label: '发货', tone: 'teal', icon: Van },
  project_file: { label: '项目', tone: 'slate', icon: Upload },
  service: { label: '售后', tone: 'rose', icon: PhoneFilled },
  servicedetail: { label: '维修', tone: 'rose', icon: Setting },
  return_product: { label: '返件', tone: 'rose', icon: RefreshLeft },
  flow_out: { label: '寄出', tone: 'cyan', icon: Van },
  flow_return: { label: '返回', tone: 'cyan', icon: RefreshLeft },
}

const ACTIVITY_FILTERS = [
  { key: 'all', label: '全部', modules: null },
  { key: 'business', label: '业务', modules: ['contract', 'quotation', 'collection', 'invoice'] },
  { key: 'production', label: '生产', modules: ['task'] },
  { key: 'delivery', label: '发货', modules: ['shipping_docs', 'flow_out'] },
  { key: 'project', label: '项目', modules: ['project_file'] },
  { key: 'service', label: '售后', modules: ['service', 'servicedetail', 'return_product', 'flow_return'] },
  { key: 'attention', label: '待关注', modules: null },
]

const pad2 = (value) => String(value).padStart(2, '0')

const parseActivityDate = (value) => {
  const match = String(value || '').match(/^(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2}))?/)
  if (!match) return null
  const date = new Date(
    Number(match[1]), Number(match[2]) - 1, Number(match[3]),
    Number(match[4] || 0), Number(match[5] || 0),
  )
  if (Number.isNaN(date.getTime())) return null
  return { date, hasTime: match[4] !== undefined }
}

const activityDayKey = (date) => (
  `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`
)

const activityDayLabel = (date) => {
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const target = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const diff = Math.round((today - target) / 86400000)
  const base = `${date.getMonth() + 1}月${date.getDate()}日`
  if (diff === 0) return `今天 · ${base}`
  if (diff === 1) return `昨天 · ${base}`
  return `${base} · 周${'日一二三四五六'[date.getDay()]}`
}

const makeActivityItem = (module, row, config) => {
  const meta = ACTIVITY_MODULE_META[module]
  const parsed = parseActivityDate(config.date)
  return {
    id: `${module}-${row.id}`,
    module,
    type: config.type || meta.label,
    tone: meta.tone,
    icon: meta.icon,
    dateObj: parsed?.date || null,
    timeLabel: parsed?.hasTime ? `${pad2(parsed.date.getHours())}:${pad2(parsed.date.getMinutes())}` : '',
    title: config.title,
    subtitle: config.subtitle || '',
    meta: (config.meta || []).filter(Boolean),
    amount: config.amount === undefined ? null : config.amount,
    amountLabel: config.amountLabel || '',
    status: config.status || '',
    statusTone: config.statusTone || '',
    attention: Boolean(config.attention),
    attentionReason: config.attentionReason || '',
    to: config.to,
  }
}

const activityItems = computed(() => {
  const items = []

  if (canSee('contract')) {
    recentContracts.value.forEach((row) => items.push(makeActivityItem('contract', row, {
      date: row.date,
      title: `合同 ${row.contract_number}`,
      subtitle: row.customer_name,
      meta: [row.saler_name ? `业务员 ${row.saler_name}` : ''],
      amount: row.total_price,
      amountLabel: '合同金额',
      to: `/contract/${row.id}`,
    })))
  }
  if (canSee('quotation')) {
    recentQuotations.value.forEach((row) => items.push(makeActivityItem('quotation', row, {
      date: row.date,
      title: '产品报价单',
      subtitle: row.customer_name,
      meta: [`${row.item_count || 0} 项明细`],
      amount: row.total_amount,
      amountLabel: '报价金额',
      to: '/quotation',
    })))
  }
  if (canSee('collection')) {
    recentCollections.value.forEach((row) => items.push(makeActivityItem('collection', row, {
      date: row.date,
      title: '回款登记',
      subtitle: row.customer_name,
      meta: [row.contract_number ? `合同 ${row.contract_number}` : ''],
      amount: row.amount,
      amountLabel: '回款金额',
      to: '/collection',
    })))
  }
  if (canSee('invoice')) {
    recentInvoices.value.forEach((row) => items.push(makeActivityItem('invoice', row, {
      date: row.date,
      title: '发票登记',
      subtitle: row.customer_name,
      meta: [row.contract_number ? `合同 ${row.contract_number}` : ''],
      amount: row.amount,
      amountLabel: '开票金额',
      to: '/invoice',
    })))
  }
  if (canSee('task')) {
    recentTasks.value.forEach((row) => items.push(makeActivityItem('task', row, {
      date: row.date,
      title: `派任务单 ${row.plan_number || '—'}`,
      subtitle: `${row.productcategory_name || '—'} · ${row.product_model || '—'}`,
      meta: [
        `${row.quantity || 0} 台`,
        row.production_man_name ? `负责人 ${row.production_man_name}` : '',
      ],
      to: '/task',
    })))
  }
  if (canSee('shipping_docs')) {
    recentShippingDocs.value.forEach((row) => items.push(makeActivityItem('shipping_docs', row, {
      date: row.factory_date,
      title: `发货资料 ${row.plan_number || '—'}`,
      subtitle: row.customer_name,
      meta: [
        `${row.productcategory_name || '—'} · ${row.product_model || '—'}`,
        row.order_number ? `订单 ${row.order_number}` : '',
      ],
      to: '/shipping-docs',
    })))
  }
  if (canSee('project_file')) {
    recentProjectDocuments.value.forEach((row) => items.push(makeActivityItem('project_file', row, {
      date: row.mtime,
      title: row.filename,
      subtitle: [
        row.contract_number ? `合同 ${row.contract_number}` : '',
        row.customer_name,
      ].filter(Boolean).join(' · '),
      meta: ['项目资料', row.source_display].filter(Boolean),
      to: row.contract_id ? `/contract-file?contract=${row.contract_id}` : '/contract-file',
    })))
  }
  if (canSee('service')) {
    recentServices.value.forEach((row) => items.push(makeActivityItem('service', row, {
      date: row.date,
      title: `售后服务 ${row.service_number}`,
      subtitle: row.customer_name,
      meta: [`型号 ${row.product_model || '—'}`],
      status: row.warranty_end_display,
      statusTone: warrantyClass(row.warranty_end),
      attention: row.warranty_end === 1,
      attentionReason: '维修中',
      to: '/service',
    })))
  }
  if (canSee('servicedetail')) {
    recentServiceDetails.value.forEach((row) => items.push(makeActivityItem('servicedetail', row, {
      date: row.repair_date,
      title: `维修记录 ${row.service_number}`,
      subtitle: row.customer_name,
      meta: [
        `维修人 ${row.repairman_name || '—'}`,
        `型号 ${row.product_model || '—'}`,
      ],
      to: '/servicedetail',
    })))
  }
  if (canSee('return_product')) {
    recentReturnProducts.value.forEach((row) => items.push(makeActivityItem('return_product', row, {
      date: row.date,
      title: `售后返件 ${row.service_number}`,
      subtitle: row.customer_name,
      meta: [`发货人 ${row.user_name || '—'}`],
      to: '/return-product',
    })))
  }
  if (canSee('flow_out')) {
    recentFlowOuts.value.forEach((row) => items.push(makeActivityItem('flow_out', row, {
      date: row.ship_date,
      title: `寄给客户 ${row.flow_number}`,
      subtitle: row.customer_name,
      meta: [
        `序列号 ${row.archive_serial || '—'}`,
        row.product_model,
      ].filter(Boolean),
      status: row.status_display,
      statusTone: row.status === 1 ? 'warning' : 'success',
      attention: row.status === 1,
      attentionReason: '在途待返回',
      to: '/flow/out',
    })))
  }
  if (canSee('flow_return')) {
    recentFlowReturns.value.forEach((row) => items.push(makeActivityItem('flow_return', row, {
      date: row.actual_return_date,
      title: `客户返回 ${row.flow_number}`,
      subtitle: row.customer_name,
      meta: [
        `序列号 ${row.archive_serial || '—'}`,
        row.productcategory_name,
      ].filter(Boolean),
      status: row.result_status_display,
      statusTone: row.result_status_display === '维修中' ? 'warning' : 'success',
      attention: row.result_status_display === '维修中',
      attentionReason: '维修中',
      to: '/flow/return',
    })))
  }

  return items.sort((a, b) => {
    const aTime = a.dateObj ? a.dateObj.getTime() : 0
    const bTime = b.dateObj ? b.dateObj.getTime() : 0
    return bTime - aTime
  })
})

const planRadar = computed(() => {
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return upcomingPlans.value.map((plan) => {
    const parsed = parseActivityDate(plan.delivery_date)
    const date = parsed?.date || null
    const days = date ? Math.round((date - today) / 86400000) : null
    let dueLabel = '未排期'
    let tone = 'muted'
    if (days !== null) {
      if (days < 0) {
        dueLabel = `逾期 ${Math.abs(days)} 天`
        tone = 'danger'
      } else if (days === 0) {
        dueLabel = '今天到期'
        tone = 'warning'
      } else if (days <= 7) {
        dueLabel = `${days} 天后`
        tone = 'warning'
      } else {
        dueLabel = `${days} 天后`
        tone = 'info'
      }
    }
    return {
      ...plan,
      day: date ? pad2(date.getDate()) : '—',
      month: date ? `${date.getMonth() + 1}月` : '',
      isOverdue: days !== null && days < 0,
      days,
      dueLabel,
      tone,
    }
  })
})

const serviceAlerts = computed(() => recentServices.value
  .filter((row) => row.warranty_end === 1))

const activityStats = computed(() => {
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const weekStart = new Date(today.getTime() - 6 * 86400000)
  const items = activityItems.value
  return {
    today: items.filter((item) => item.dateObj && activityDayKey(item.dateObj) === activityDayKey(today)).length,
    week: items.filter((item) => item.dateObj && item.dateObj >= weekStart).length,
    attention: items.filter((item) => item.attention).length,
    modules: new Set(items.map((item) => item.module)).size,
  }
})

const activityFilterOptions = computed(() => ACTIVITY_FILTERS
  .map((filter) => {
    let count = 0
    if (filter.key === 'all') count = activityItems.value.length
    else if (filter.key === 'attention') count = activityItems.value.filter((item) => item.attention).length
    else count = activityItems.value.filter((item) => filter.modules.includes(item.module)).length
    return { ...filter, count }
  })
  .filter((filter) => filter.key === 'all' || filter.count > 0))

const filteredActivityItems = computed(() => {
  const key = activityFilter.value
  if (key === 'all') return activityItems.value
  if (key === 'attention') return activityItems.value.filter((item) => item.attention)
  const filter = ACTIVITY_FILTERS.find((item) => item.key === key)
  return filter?.modules
    ? activityItems.value.filter((item) => filter.modules.includes(item.module))
    : activityItems.value
})

const activityGroups = computed(() => {
  const groups = []
  const byDay = new Map()
  filteredActivityItems.value.slice(0, activityLimit.value).forEach((item) => {
    const key = item.dateObj ? activityDayKey(item.dateObj) : 'unknown'
    let group = byDay.get(key)
    if (!group) {
      group = {
        key,
        label: item.dateObj ? activityDayLabel(item.dateObj) : '日期未知',
        items: [],
      }
      byDay.set(key, group)
      groups.push(group)
    }
    group.items.push(item)
  })
  return groups
})

const moduleStats = computed(() => {
  const counts = new Map()
  activityItems.value.forEach((item) => {
    counts.set(item.module, (counts.get(item.module) || 0) + 1)
  })
  const total = activityItems.value.length || 1
  return [...counts.entries()]
    .map(([module, count]) => {
      const meta = ACTIVITY_MODULE_META[module]
      return {
        key: module,
        label: meta.label,
        tone: meta.tone,
        count,
        percent: Math.max(4, Math.round((count / total) * 100)),
      }
    })
    .sort((a, b) => b.count - a.count)
    .slice(0, 6)
})

const setActivityFilter = (key) => {
  activityFilter.value = key
  activityLimit.value = 12
}

const warrantyClass = (val) => val === 1 ? 'danger' : val === 2 ? 'warning' : 'success'

const yearChartOption = computed(() => {
  const colors = pickColors(charts.value.year_values.length)
  return {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 18, right: 18, top: 34, bottom: 28, containLabel: true },
    xAxis: {
      type: 'category', data: charts.value.year_labels,
      axisLine: { lineStyle: { color: 'rgba(0,120,224,0.2)' } },
      axisLabel: { color: '#4a5a6a', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#4a5a6a', fontSize: 11 },
      splitLine: { lineStyle: { color: 'rgba(0,120,224,0.06)' } },
    },
    series: [{
      name: '合同金额', type: 'bar', data: charts.value.year_values, barMaxWidth: 48,
      itemStyle: {
        borderRadius: [6, 6, 0, 0],
        color: (params) => {
          const c = colors[params.dataIndex % colors.length]
          return { type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: c }, { offset: 1, color: c }] }
        },
      },
      emphasis: { itemStyle: { shadowBlur: 12, shadowColor: 'rgba(0,120,224,0.35)' } },
    }],
  }
})

// 电源装配图表当前未在首页展示（三图并排过挤），配置与接口数据保留，恢复时在模板加回 panel 即可。
// 柱色沿用首页业绩柱的取色方式：pickColors 随机打乱色环后逐柱分配。
const assemblyChartOption = computed(() => {
  const labels = charts.value.assembly_labels || []
  const values = charts.value.assembly_values || []
  const planFrom = charts.value.assembly_plan_from_year || 2023
  const colors = pickColors(values.length)
  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const p = params[0]
        const year = Number(p.name)
        const source = year < planFrom ? '历史台账' : '生产计划'
        return `${p.name} 年<br/>电源装配：<b>${p.value}</b> 台<br/><span style="color:#909399;font-size:11px">数据来源：${source}</span>`
      },
    },
    grid: { left: 18, right: 18, top: 34, bottom: 28, containLabel: true },
    xAxis: {
      type: 'category', data: labels,
      axisLine: { lineStyle: { color: 'rgba(0,120,224,0.2)' } },
      axisLabel: { color: '#4a5a6a', fontSize: 11 },
    },
    yAxis: {
      type: 'value',
      name: '台',
      nameTextStyle: { color: '#909399', fontSize: 11 },
      axisLabel: { color: '#4a5a6a', fontSize: 11 },
      splitLine: { lineStyle: { color: 'rgba(0,120,224,0.06)' } },
    },
    series: [{
      name: '电源装配数量', type: 'bar', data: values, barMaxWidth: 44,
      label: { show: true, position: 'top', color: '#4a5a6a', fontSize: 11 },
      labelLayout: { hideOverlap: true },
      itemStyle: {
        borderRadius: [6, 6, 0, 0],
        color: (params) => {
          const c = colors[params.dataIndex % colors.length]
          return { type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [{ offset: 0, color: c }, { offset: 1, color: c }] }
        },
      },
      emphasis: { itemStyle: { shadowBlur: 12, shadowColor: 'rgba(0,120,224,0.35)' } },
    }],
  }
})

const pieOption = (labels, values, name, formatter = '{b}: ¥{c}') => ({
  tooltip: { trigger: 'item', formatter },
  legend: {
    bottom: 0, type: 'scroll', orient: 'horizontal',
    textStyle: { color: '#4a5a6a', fontSize: 11 },
    itemWidth: 12, itemHeight: 8, pageIconSize: 8,
  },
  series: [{
    name, type: 'pie', radius: ['38%', '64%'], center: ['50%', '44%'],
    avoidLabelOverlap: true, label: { color: '#4a5a6a', fontSize: 11 },
    data: labels.map((label, i) => ({ name: label, value: values[i] })),
    itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
    color: pickColors(labels.length),
    emphasis: { itemStyle: { shadowBlur: 14, shadowColor: 'rgba(0,120,224,0.3)' } },
  }],
})

const pieChartOption = computed(() => pieOption(
  charts.value.pie_labels || [], charts.value.pie_values || [], '客户业绩',
))

const financeChartOption = computed(() => {
  const labels = charts.value.monthly_labels || []
  const series = []
  if (canSee('collection')) {
    series.push({
      name: '回款', type: 'line', smooth: true, symbol: 'circle', symbolSize: 6,
      data: charts.value.monthly_collection_values || [],
      lineStyle: { width: 2, color: '#0078d4' }, itemStyle: { color: '#0078d4' },
      areaStyle: {
        color: {
          type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(0,120,212,0.18)' },
            { offset: 1, color: 'rgba(0,120,212,0)' },
          ],
        },
      },
    })
  }
  if (canSee('invoice')) {
    series.push({
      name: '开票', type: 'line', smooth: true, symbol: 'circle', symbolSize: 6,
      data: charts.value.monthly_invoice_values || [],
      lineStyle: { width: 2, color: '#f59e0b' }, itemStyle: { color: '#f59e0b' },
    })
  }
  return {
    tooltip: { trigger: 'axis', valueFormatter: (value) => '¥' + fmt(value) },
    legend: { top: 0, right: 0, textStyle: { color: '#4a5a6a', fontSize: 11 } },
    grid: { left: 18, right: 18, top: 34, bottom: 28, containLabel: true },
    xAxis: {
      type: 'category', data: labels,
      axisLine: { lineStyle: { color: 'rgba(0,120,224,0.2)' } },
      axisLabel: { color: '#4a5a6a', fontSize: 10, rotate: labels.length > 8 ? 30 : 0 },
    },
    yAxis: {
      type: 'value',
      axisLabel: {
        color: '#4a5a6a', fontSize: 11,
        formatter: (value) => value >= 10000 ? `${value / 10000}万` : value,
      },
      splitLine: { lineStyle: { color: 'rgba(0,120,224,0.06)' } },
    },
    series,
  }
})

const load = async () => {
  try {
    const data = await request.get('/home/')
    todayText.value = data.today
    visible.value = data.visible || {}
    metrics.value = data.metrics || {}
    recentContracts.value = data.recent_contracts || []
    recentQuotations.value = data.recent_quotations || []
    recentTasks.value = data.recent_tasks || []
    recentShippingDocs.value = data.recent_shipping_docs || []
    recentProjectDocuments.value = data.recent_project_documents || []
    upcomingPlans.value = data.upcoming_plans || []
    recentCollections.value = data.recent_collections || []
    recentInvoices.value = data.recent_invoices || []
    recentServices.value = data.recent_services || []
    recentServiceDetails.value = data.recent_servicedetails || []
    recentReturnProducts.value = data.recent_return_products || []
    recentFlowOuts.value = data.recent_flow_outs || []
    recentFlowReturns.value = data.recent_flow_returns || []
    charts.value = data.charts || {}
  } catch (e) {}
}

onMounted(load)
</script>

<style scoped>
.home-page { animation: fadeIn .35s ease; }
@keyframes fadeIn { from{opacity:0;transform:translateY(6px)} to{opacity:1;transform:none} }

/* ── Hero ── */
.home-hero {
  position: relative; overflow: hidden; border-radius: var(--radius-xl);
  padding: 32px 36px; margin-bottom: 22px;
  background: linear-gradient(120deg, var(--navy-900) 0%, var(--navy-800) 52%, #0a3f78 100%);
  border: 1px solid rgba(0,120,224,0.22);
  box-shadow: 0 1px 3px rgba(15,40,70,0.12), 0 12px 36px rgba(0,31,63,0.16);
}
.hero-glow { position: absolute; border-radius: 50%; pointer-events: none; }
.glow-1 { top: -60px; right: -40px; width: 260px; height: 260px; background: radial-gradient(circle, rgba(0,120,224,0.18) 0%, transparent 70%); }
.glow-2 { bottom: -80px; left: 30%; width: 200px; height: 200px; background: radial-gradient(circle, rgba(0,120,224,0.12) 0%, transparent 70%); }
.hero-label {
  display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px;
  border-radius: 999px; background: rgba(0,120,224,0.1); border: 1px solid rgba(0,120,224,0.3);
  color: var(--navy-300); font-size: 12px; font-weight: 600; letter-spacing: 1px;
}
.home-hero h3 { margin: 14px 0 6px; color: var(--text-bright); font-size: 26px; font-weight: 700; text-shadow: 0 0 24px rgba(0,120,224,0.3); }
.hero-sub { margin: 0; color: var(--navy-300); font-size: 13px; }
.hero-actions { margin-top: 18px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.hero-link {
  display: inline-flex; align-items: center; gap: 5px; margin-left: 6px;
  color: var(--navy-300); font-size: 12.5px; text-decoration: none;
}
.hero-link:hover { color: #fff; }
.hero-link span { transition: transform var(--dur) var(--ease); }
.hero-link:hover span { transform: translateX(3px); }
.btn-cyber {
  background: linear-gradient(135deg, var(--navy-500), var(--navy-700)) !important;
  border: none !important; color: #fff !important;
  box-shadow: 0 4px 16px rgba(0,120,224,0.35) !important;
}

.home-anchor-nav {
  display: flex; align-items: center; gap: 6px; flex-wrap: wrap;
  margin: -6px 0 18px;
}
.home-anchor-nav a {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 6px 12px; border-radius: 999px; border: 1px solid var(--border);
  background: var(--bg-card); color: var(--text-sub); font-size: 12px;
  text-decoration: none; transition: all var(--dur) var(--ease);
}
.home-anchor-nav a:hover {
  color: var(--navy-600); border-color: var(--border-bright); background: var(--navy-50);
}

/* ── 指标卡片 ── */
.metric-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px,1fr)); gap: 16px; margin-bottom: 22px; }
.home-card {
  position: relative; border-radius: var(--radius-lg); padding: 18px 20px;
  background: var(--bg-card); border: 1px solid var(--border);
  box-shadow: var(--shadow-sm);
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease),
              border-color var(--dur) var(--ease);
  overflow: hidden;
}
.home-card:hover {
  transform: translateY(-3px);
  border-color: var(--border-bright);
  box-shadow: var(--shadow-md);
}
.card-accent { position: absolute; top: 0; left: 0; right: 0; height: 3px; }
.color-0 .card-accent { background: linear-gradient(90deg, var(--navy-500), transparent); }
.color-1 .card-accent { background: linear-gradient(90deg, var(--navy-600), transparent); }
.color-2 .card-accent { background: linear-gradient(90deg, #8b5cf6, transparent); }
.color-3 .card-accent { background: linear-gradient(90deg, #f59e0b, transparent); }
.color-4 .card-accent { background: linear-gradient(90deg, #d32f2f, transparent); }
.color-5 .card-accent { background: linear-gradient(90deg, var(--navy-500), transparent); }
.card-body { position: relative; z-index: 1; }
.metric-label { display: flex; align-items: center; gap: 6px; color: var(--text-sub); font-size: 12px; font-weight: 600; letter-spacing: .5px; }
.metric-label .el-icon { font-size: 14px; }
.color-0 .metric-label .el-icon { color: var(--navy-500); }
.color-1 .metric-label .el-icon { color: var(--navy-600); }
.color-2 .metric-label .el-icon { color: #8b5cf6; }
.color-3 .metric-label .el-icon { color: #f5a623; }
.color-4 .metric-label .el-icon { color: #d32f2f; }
.color-5 .metric-label .el-icon { color: var(--navy-500); }
.metric-value { margin-top: 10px; font-size: 26px; font-weight: 700; color: var(--text-main); line-height: 1.1; letter-spacing: -0.5px; }
.metric-note { margin-top: 5px; color: var(--text-dim); font-size: 11px; }
.metric-note.note-danger { color: #c62828; font-weight: 600; }

/* ── 图表 ── */
.chart-grid {
  display: grid; grid-template-columns: repeat(3, minmax(0,1fr));
  gap: 18px; margin-bottom: 22px;
}
.chart-span-2 { grid-column: span 2; }
/* 回款开票与装配趋势固定同排，1:1 等宽；只有一项权限时独占整行 */
.chart-pair {
  grid-column: 1 / -1;
  display: grid; grid-template-columns: repeat(2, minmax(0,1fr));
  gap: 18px;
}
.chart-pair.is-single { grid-template-columns: 1fr; }
.panel {
  border-radius: var(--radius-lg); background: var(--bg-card);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-sm); overflow: hidden;
  transition: box-shadow var(--dur) var(--ease), border-color var(--dur) var(--ease);
}
.panel:hover { box-shadow: var(--shadow-md); border-color: var(--border-bright); }
.panel-heading {
  display: flex; align-items: center; gap: 8px; padding: 11px 18px;
  border-bottom: 1px solid var(--border-soft); color: var(--text-main);
  font-size: 13.5px; font-weight: 620;
}
.panel-heading .el-icon { color: var(--navy-500); font-size: 15px; }
.panel-hint { margin-left: auto; color: var(--text-dim); font-size: 11px; font-weight: 400; }
.panel-body { padding: 12px; }

/* ── 区块标题 ── */
.section-title { display: flex; align-items: center; justify-content: space-between; margin: 22px 0 12px; scroll-margin-top: 72px; }
.section-title h4 { display: flex; align-items: center; gap: 7px; margin: 0; color: var(--text-main); font-size: 15px; font-weight: 600; }
.section-title h4 .el-icon { color: var(--navy-500); }
.section-hint { color: var(--text-dim); font-size: 11.5px; }
.see-all { color: var(--navy-500); font-size: 12px; text-decoration: none; font-weight: 500; margin-left: auto; }
.see-all:hover { text-decoration: underline; }

/* ── 全站栏目 ── */
.menu-group-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(300px,1fr));
  align-items: start; gap: 16px; margin-bottom: 22px;
}
.menu-group-card {
  --group-accent: var(--navy-500);
  --group-soft: var(--navy-50);
  position: relative; overflow: hidden;
  border: 1px solid var(--border); border-radius: var(--radius-lg); background: var(--bg-card);
  box-shadow: var(--shadow-sm);
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease),
              border-color var(--dur) var(--ease);
}
.menu-group-card::before {
  content: ''; position: absolute; left: 0; top: 14px; bottom: 14px; width: 3px;
  border-radius: 0 3px 3px 0; background: var(--group-accent); opacity: .75;
}
.menu-group-card.tone-0 { --group-accent: #0078e0; --group-soft: #eaf3fc; }
.menu-group-card.tone-1 { --group-accent: #0f766f; --group-soft: #e8f7f5; }
.menu-group-card.tone-2 { --group-accent: #5b5bd6; --group-soft: #efeffd; }
.menu-group-card.tone-3 { --group-accent: #b45309; --group-soft: #fff7ed; }
.menu-group-card.tone-4 { --group-accent: #7a5bb5; --group-soft: #f4effb; }
.menu-group-card.tone-5 { --group-accent: #4b6b8a; --group-soft: #eef3f8; }
.menu-group-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--border-bright); }
.menu-group-head {
  display: flex; align-items: center; gap: 10px;
  padding: 14px 16px 11px 18px; border-bottom: 1px solid var(--border-soft);
}
.menu-group-icon {
  display: flex; align-items: center; justify-content: center; width: 32px; height: 32px;
  border-radius: 9px; background: var(--group-soft); color: var(--group-accent); font-size: 16px;
  flex: none;
}
.menu-group-title {
  flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-main); font-size: 13.5px; font-weight: 650;
}
.menu-group-count {
  margin-left: auto; padding: 2px 8px; border-radius: 999px;
  background: var(--group-soft); color: var(--group-accent);
  font-size: 10.5px; font-weight: 600; white-space: nowrap;
}
.menu-group-links { display: grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap: 3px 6px; padding: 9px 10px 12px 12px; }
.menu-chip {
  display: flex; align-items: center; gap: 6px; min-width: 0;
  padding: 6px 8px; border-radius: 7px; border: 1px solid transparent;
  background: transparent; color: var(--text-sub); font-size: 12px;
  text-decoration: none; transition: all var(--dur) var(--ease);
}
.menu-chip .el-icon {
  width: 18px; height: 18px; padding: 3px; box-sizing: border-box;
  border-radius: 5px; background: var(--group-soft); color: var(--group-accent);
  font-size: 12px; flex: none;
}
.menu-chip-text { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.menu-chip:hover { background: var(--group-soft); color: var(--group-accent); transform: translateX(2px); }

/* ── 业务动态 ── */
.activity-shell { margin-bottom: 22px; }
.activity-summary {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px; margin-bottom: 14px;
}
.activity-stat {
  display: flex; align-items: center; gap: 11px; min-width: 0;
  padding: 13px 15px; border: 1px solid var(--border); border-radius: var(--radius-lg);
  background: var(--bg-card); box-shadow: var(--shadow-sm);
  transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease),
              border-color var(--dur) var(--ease), background var(--dur) var(--ease);
}
.activity-stat.is-clickable { cursor: pointer; }
.activity-stat.is-clickable:hover {
  transform: translateY(-2px); border-color: var(--border-bright); box-shadow: var(--shadow-md);
}
.activity-stat.is-active { border-color: #f0b45b; background: #fffaf2; }
.stat-icon {
  display: inline-flex; align-items: center; justify-content: center;
  width: 36px; height: 36px; border-radius: 11px; flex: none;
  background: var(--navy-50); color: var(--navy-600); font-size: 17px;
}
.stat-icon.green { background: #ecfdf5; color: #047857; }
.stat-icon.violet { background: #f5f3ff; color: #6d28d9; }
.stat-icon.alert { background: #fff7ed; color: #b45309; }
.stat-copy { min-width: 0; }
.stat-copy strong {
  display: block; color: var(--text-main); font-size: 22px; line-height: 1.05;
  letter-spacing: -0.5px; font-variant-numeric: tabular-nums;
}
.stat-copy span { display: block; margin-top: 3px; color: var(--text-sub); font-size: 11.5px; font-weight: 600; }
.activity-stat small { margin-left: auto; color: var(--text-dim); font-size: 10.5px; white-space: nowrap; }

.activity-layout { display: grid; grid-template-columns: minmax(0, 1fr) 320px; gap: 18px; align-items: start; }
.activity-feed { overflow: hidden; }
.activity-toolbar {
  display: flex; align-items: center; gap: 12px; flex-wrap: wrap;
  padding: 12px 16px; border-bottom: 1px solid var(--border-soft);
}
.activity-filters { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.activity-filters button {
  display: inline-flex; align-items: center; gap: 5px; padding: 5px 10px;
  border: 1px solid var(--border); border-radius: 999px; background: var(--bg-subtle);
  color: var(--text-sub); font-size: 11.5px; font-weight: 600; cursor: pointer;
  transition: all var(--dur) var(--ease);
}
.activity-filters button em {
  font-style: normal; padding: 0 5px; border-radius: 999px;
  background: #fff; color: var(--text-dim); font-size: 10px;
}
.activity-filters button:hover { border-color: var(--border-bright); color: var(--navy-600); }
.activity-filters button.is-active {
  background: var(--navy-600); border-color: var(--navy-600); color: #fff;
  box-shadow: 0 4px 12px rgba(0, 120, 224, 0.22);
}
.activity-filters button.is-active em { background: rgba(255, 255, 255, 0.2); color: #fff; }
.activity-feed-count { margin-left: auto; color: var(--text-dim); font-size: 11px; white-space: nowrap; }

.activity-timeline { padding: 4px 16px 16px; }
.activity-day { margin-top: 12px; }
.activity-day-head { display: flex; align-items: center; gap: 8px; padding: 8px 0 7px; }
.day-label { color: var(--text-main); font-size: 12px; font-weight: 700; letter-spacing: .2px; }
.day-count {
  padding: 1px 7px; border-radius: 999px; background: var(--bg-subtle);
  color: var(--text-dim); font-size: 10px; font-weight: 600;
}
.activity-day-list { position: relative; display: flex; flex-direction: column; gap: 8px; }
.activity-day-list::before {
  content: ''; position: absolute; left: 53px; top: 16px; bottom: 16px;
  width: 1px; background: var(--border-soft);
}
.activity-item {
  --tone: var(--navy-500); --tone-soft: var(--navy-50);
  display: grid; grid-template-columns: 44px 18px minmax(0, 1fr); align-items: stretch;
}
.act-tone-blue { --tone: #0078e0; --tone-soft: #eaf3fc; }
.act-tone-violet { --tone: #7c3aed; --tone-soft: #f4efff; }
.act-tone-green { --tone: #0f9d76; --tone-soft: #e9f8f2; }
.act-tone-amber { --tone: #d97706; --tone-soft: #fff7e8; }
.act-tone-indigo { --tone: #4f46e5; --tone-soft: #eef2ff; }
.act-tone-teal { --tone: #0f766e; --tone-soft: #e8f7f5; }
.act-tone-slate { --tone: #475569; --tone-soft: #f1f5f9; }
.act-tone-rose { --tone: #be123c; --tone-soft: #fff1f3; }
.act-tone-cyan { --tone: #0891b2; --tone-soft: #ecfeff; }
.activity-time {
  padding-top: 15px; text-align: right; color: var(--text-dim);
  font-size: 10px; font-variant-numeric: tabular-nums; white-space: nowrap;
}
.activity-axis { position: relative; display: flex; justify-content: center; }
.activity-dot {
  display: block; width: 8px; height: 8px; margin-top: 17px; border-radius: 50%;
  background: var(--tone); box-shadow: 0 0 0 3px var(--tone-soft); flex: none;
}
.activity-card {
  display: flex; align-items: center; gap: 12px; min-width: 0;
  padding: 11px 13px; border: 1px solid var(--border-soft); border-radius: 12px;
  background: var(--bg-card); color: inherit; text-decoration: none;
  transition: transform var(--dur) var(--ease), border-color var(--dur) var(--ease),
              box-shadow var(--dur) var(--ease), background var(--dur) var(--ease);
}
.activity-card:hover {
  transform: translateX(2px); border-color: var(--border-bright);
  background: linear-gradient(90deg, var(--tone-soft), var(--bg-card) 42%);
  box-shadow: var(--shadow-sm);
}
.activity-icon {
  display: inline-flex; align-items: center; justify-content: center;
  width: 34px; height: 34px; border-radius: 10px; flex: none;
  background: var(--tone-soft); color: var(--tone); font-size: 16px;
}
.activity-main { display: flex; flex-direction: column; min-width: 0; flex: 1; }
.activity-line { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.activity-type {
  padding: 1px 7px; border-radius: 999px; background: var(--tone-soft);
  color: var(--tone); font-size: 10px; font-weight: 700; letter-spacing: .2px;
}
.activity-alert {
  padding: 1px 7px; border-radius: 999px; background: #fff7ed;
  color: #b45309; font-size: 10px; font-weight: 600;
}
.activity-title {
  margin-top: 5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-main); font-size: 13.5px; font-weight: 650;
}
.activity-sub {
  margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-sub); font-size: 11.5px;
}
.activity-meta {
  display: flex; align-items: center; gap: 4px 8px; flex-wrap: wrap;
  margin-top: 5px; color: var(--text-dim); font-size: 10.5px;
}
.activity-meta span:not(:first-child)::before { content: '·'; margin-right: 8px; color: var(--border-bright); }
.activity-side {
  display: flex; flex-direction: column; align-items: flex-end; justify-content: center;
  gap: 2px; min-width: 88px; margin-left: 6px; flex: none;
}
.activity-amount {
  color: var(--navy-700); font-size: 14px; font-weight: 700;
  font-variant-numeric: tabular-nums; white-space: nowrap;
}
.activity-amount-label { color: var(--text-dim); font-size: 10px; }
.activity-arrow {
  margin-top: 2px; color: var(--border-bright); font-size: 18px; line-height: 1;
  transition: color var(--dur) var(--ease), transform var(--dur) var(--ease);
}
.activity-card:hover .activity-arrow { color: var(--tone); transform: translateX(3px); }
.activity-more {
  display: block; width: 100%; margin-top: 14px; padding: 9px;
  border: 1px dashed var(--border); border-radius: 10px; background: var(--bg-subtle);
  color: var(--navy-600); font-size: 12px; font-weight: 600; cursor: pointer;
  transition: all var(--dur) var(--ease);
}
.activity-more:hover { border-color: var(--border-bright); background: var(--navy-50); }
.activity-more span { margin-left: 4px; color: var(--text-dim); font-weight: 500; }
.activity-empty {
  display: flex; flex-direction: column; align-items: center; gap: 6px;
  padding: 48px 20px; text-align: center; color: var(--text-dim);
}
.activity-empty .el-icon { color: var(--border-bright); font-size: 26px; }
.activity-empty strong { color: var(--text-sub); font-size: 13px; font-weight: 600; }
.activity-empty span { font-size: 11.5px; }

.activity-sidebar { display: flex; flex-direction: column; gap: 14px; align-self: start; }
.insight-card {
  border: 1px solid var(--border); border-radius: var(--radius-lg);
  background: var(--bg-card); box-shadow: var(--shadow-sm); overflow: hidden;
}
.insight-head {
  display: flex; align-items: center; gap: 9px; padding: 12px 14px;
  border-bottom: 1px solid var(--border-soft);
}
.insight-icon {
  display: inline-flex; align-items: center; justify-content: center;
  width: 30px; height: 30px; border-radius: 9px; flex: none;
  background: var(--navy-50); color: var(--navy-600); font-size: 15px;
}
.insight-icon.warn { background: #fff7ed; color: #b45309; }
.insight-copy { min-width: 0; }
.insight-copy strong { display: block; color: var(--text-main); font-size: 12.5px; font-weight: 650; }
.insight-copy small { display: block; margin-top: 2px; color: var(--text-dim); font-size: 10.5px; }
.insight-count {
  margin-left: auto; padding: 2px 7px; border-radius: 999px;
  background: var(--navy-50); color: var(--navy-600); font-size: 10.5px; font-weight: 700;
}
.insight-empty { padding: 20px 14px; text-align: center; color: var(--text-dim); font-size: 11.5px; }
.insight-more {
  display: flex; align-items: center; justify-content: center; gap: 4px;
  padding: 9px; border-top: 1px solid var(--border-soft);
  color: var(--navy-600); font-size: 11.5px; font-weight: 600; text-decoration: none;
}
.insight-more:hover { background: var(--navy-50); }

.plan-list { padding: 6px 10px; }
.plan-row {
  display: flex; align-items: center; gap: 9px; padding: 8px 6px;
  border-radius: 9px; color: inherit; text-decoration: none;
  transition: background var(--dur) var(--ease);
}
.plan-row + .plan-row { border-top: 1px solid var(--border-soft); }
.plan-row:hover { background: var(--navy-50); }
.plan-date {
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  width: 38px; height: 38px; border-radius: 10px; flex: none;
  background: var(--bg-subtle); color: var(--text-main);
}
.plan-row.is-overdue .plan-date { background: #fef2f2; color: #b91c1c; }
.plan-date strong { font-size: 15px; line-height: 1; }
.plan-date small { margin-top: 2px; color: var(--text-dim); font-size: 9.5px; }
.plan-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.plan-title {
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-main); font-size: 12px; font-weight: 650;
}
.plan-sub {
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-sub); font-size: 10.5px;
}
.plan-status { color: var(--text-dim); font-size: 10px; }
.plan-badge {
  padding: 2px 7px; border-radius: 999px; font-size: 10px; font-weight: 700;
  white-space: nowrap; flex: none;
}
.plan-badge.danger { background: #fef2f2; color: #b91c1c; }
.plan-badge.warning { background: #fff7ed; color: #b45309; }
.plan-badge.info { background: var(--navy-50); color: var(--navy-600); }
.plan-badge.muted { background: var(--bg-subtle); color: var(--text-dim); }

.alert-list { padding: 6px 10px; }
.alert-row {
  display: flex; align-items: center; gap: 9px; padding: 8px 6px;
  border-radius: 9px; color: inherit; text-decoration: none;
  transition: background var(--dur) var(--ease);
}
.alert-row + .alert-row { border-top: 1px solid var(--border-soft); }
.alert-row:hover { background: #fffaf2; }
.alert-dot {
  width: 7px; height: 7px; border-radius: 50%; flex: none;
  background: #f59e0b; box-shadow: 0 0 0 3px #fff7ed;
}
.alert-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.alert-title {
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-main); font-size: 12px; font-weight: 650;
}
.alert-sub {
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  color: var(--text-dim); font-size: 10.5px;
}
.alert-badge {
  padding: 2px 7px; border-radius: 999px; background: #fff7ed;
  color: #b45309; font-size: 10px; font-weight: 700; white-space: nowrap; flex: none;
}

.mix-list { display: flex; flex-direction: column; gap: 8px; padding: 9px 14px 13px; }
.mix-row { display: grid; grid-template-columns: 8px 46px minmax(0, 1fr) 24px; align-items: center; gap: 7px; }
.mix-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--tone); }
.mix-label { color: var(--text-sub); font-size: 10.5px; }
.mix-bar { height: 6px; border-radius: 999px; background: var(--bg-subtle); overflow: hidden; }
.mix-bar i { display: block; height: 100%; border-radius: inherit; background: var(--tone); opacity: .8; }
.mix-count { text-align: right; color: var(--text-dim); font-size: 10px; font-variant-numeric: tabular-nums; }

.empty { padding: 24px 0; text-align: center; color: var(--text-dim); white-space: normal; font-size: 13px; }

.status-pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 1px 9px; border-radius: 999px; font-size: 11px; font-weight: 600;
  background: var(--navy-50); color: var(--navy-600);
}
/* 状态点：颜色跟着状态语义走，比纯文字色块更容易在扫视时区分 */
.status-pill::before {
  content: ''; width: 5px; height: 5px; border-radius: 50%;
  background: currentColor; opacity: .75; flex: none;
}
.status-pill.warning { background: #fff7ed; color: #b45309; }
.status-pill.danger { background: #fef2f2; color: #b91c1c; }
.status-pill.success { background: #eef3f8; color: var(--navy-700); }
@media (max-width: 1200px) {
  .chart-grid { grid-template-columns: repeat(2, minmax(0,1fr)); }
}
@media (max-width: 1240px) {
  .activity-layout { grid-template-columns: 1fr; }
  .activity-sidebar { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 991px) {
  .chart-grid { grid-template-columns: 1fr; }
  .chart-span-2 { grid-column: span 1; }
  .chart-pair { grid-template-columns: 1fr; }
  .activity-summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .activity-sidebar { grid-template-columns: 1fr; }
  .menu-group-grid { grid-template-columns: repeat(auto-fit, minmax(240px,1fr)); }
}
@media (max-width: 640px) {
  .metric-grid { grid-template-columns: 1fr; }
  .home-hero { padding: 24px 20px; }
  .home-hero h3 { font-size: 20px; }
  .hero-actions .el-button { margin-left: 0; }
  .chart-grid { gap: 14px; }
  .chart-pair { gap: 14px; }
  .home-anchor-nav { gap: 5px; }
  .activity-summary { gap: 8px; }
  .activity-stat { padding: 10px 11px; gap: 8px; }
  .stat-icon { width: 30px; height: 30px; border-radius: 9px; font-size: 14px; }
  .stat-copy strong { font-size: 18px; }
  .activity-stat small { display: none; }
  .activity-toolbar { padding: 10px 12px; gap: 8px; }
  .activity-timeline { padding: 2px 12px 12px; }
  .activity-item { grid-template-columns: 0 18px minmax(0, 1fr); }
  .activity-time { display: none; }
  .activity-day-list::before { left: 9px; }
  .activity-card { padding: 10px 11px; gap: 9px; }
  .activity-icon { width: 30px; height: 30px; border-radius: 9px; font-size: 14px; }
  .activity-side { min-width: 70px; }
  .activity-amount { font-size: 12.5px; }
  .activity-meta { display: none; }
}
@media (max-width: 480px) {
  .menu-group-links { grid-template-columns: 1fr; }
  .activity-summary { grid-template-columns: 1fr 1fr; }
  .activity-feed-count { display: none; }
  .activity-side { min-width: 64px; }
}
</style>
