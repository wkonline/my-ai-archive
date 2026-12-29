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

    <!-- 数据列表：合同 / 报价单 / 回款 / 发票 / 生产计划 / 派任务单 / 发货资料 / 项目资料 / 售后 -->
    <div class="section-title" id="activity">
      <h4><el-icon><List /></el-icon>业务动态</h4>
      <span class="section-hint">最新单据与售后记录</span>
    </div>
    <div class="home-lists">
      <div class="panel home-table" v-if="canSee('contract') && recentContracts.length">
        <div class="panel-heading"><el-icon><Document /></el-icon><span>最新合同</span><span class="panel-count" v-if="recentContracts.length">{{ recentContracts.length }}</span><router-link to="/contract" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-contract">合同号</th><th class="col-customer">客户</th><th>业务员</th><th class="col-date">日期</th><th class="col-amount">金额</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentContracts" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td><router-link :to="`/contract/${row.id}`">{{ row.contract_number }}</router-link></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td>{{ row.saler_name }}</td>
              <td>{{ row.date }}</td>
              <td class="amount-cell">{{ fmt(row.total_price) }}</td>
            </tr>
            <tr v-if="!recentContracts.length"><td colspan="6" class="empty">暂无合同数据</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('quotation') && recentQuotations.length">
        <div class="panel-heading"><el-icon><Document /></el-icon><span>最新产品报价单</span><span class="panel-count" v-if="recentQuotations.length">{{ recentQuotations.length }}</span><router-link to="/quotation" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-customer">客户</th><th class="col-date">报价日期</th><th class="col-amount">报价金额</th><th class="col-status">明细</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentQuotations" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td>{{ row.date }}</td>
              <td class="amount-cell">{{ fmt(row.total_amount) }}</td>
              <td><span class="status-pill">{{ row.item_count }} 项</span></td>
            </tr>
            <tr v-if="!recentQuotations.length"><td colspan="5" class="empty">暂无产品报价单</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('collection') && recentCollections.length">
        <div class="panel-heading"><el-icon><Money /></el-icon><span>最新回款</span><span class="panel-count" v-if="recentCollections.length">{{ recentCollections.length }}</span><router-link to="/collection" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-customer">客户</th><th class="col-contract">合同</th><th class="col-date">日期</th><th class="col-amount">金额</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentCollections" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td><router-link :to="`/contract/${row.contract_id}`">{{ row.contract_number }}</router-link></td>
              <td>{{ row.date }}</td>
              <td class="amount-cell">{{ fmt(row.amount) }}</td>
            </tr>
            <tr v-if="!recentCollections.length"><td colspan="5" class="empty">暂无回款数据</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('invoice') && recentInvoices.length">
        <div class="panel-heading"><el-icon><List /></el-icon><span>最新发票</span><span class="panel-count" v-if="recentInvoices.length">{{ recentInvoices.length }}</span><router-link to="/invoice" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-customer">客户</th><th class="col-contract">合同</th><th class="col-date">日期</th><th class="col-amount">金额</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentInvoices" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td><router-link :to="`/contract/${row.contract_id}`">{{ row.contract_number }}</router-link></td>
              <td>{{ row.date }}</td>
              <td class="amount-cell">{{ fmt(row.amount) }}</td>
            </tr>
            <tr v-if="!recentInvoices.length"><td colspan="5" class="empty">暂无发票数据</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('plan') && upcomingPlans.length">
        <div class="panel-heading"><el-icon><Calendar /></el-icon><span>最新生产计划</span><span class="panel-count" v-if="upcomingPlans.length">{{ upcomingPlans.length }}</span><router-link to="/plan" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-contract">合同</th><th class="col-code">产品</th><th class="col-code">型号</th><th class="col-date">交货日期</th><th class="col-status">状态</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in upcomingPlans" :key="row.id" :class="{ 'is-overdue': row.is_overdue }">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td><router-link :to="`/contract/${row.contract_id}`">{{ row.contract_number }}</router-link></td>
              <td>{{ row.productcategory_name }}</td>
              <td :title="row.product_model">{{ row.product_model }}</td>
              <td :class="{ 'overdue-date': row.is_overdue }">{{ row.delivery_date }}</td>
              <td><span class="status-pill" :class="statusClass(row.completed_status)">{{ row.completed_status_display }}</span></td>
            </tr>
            <tr v-if="!upcomingPlans.length"><td colspan="6" class="empty">暂无生产计划</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('task') && recentTasks.length">
        <div class="panel-heading"><el-icon><Postcard /></el-icon><span>最新派任务单</span><span class="panel-count" v-if="recentTasks.length">{{ recentTasks.length }}</span><router-link to="/task" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-contract">合同</th><th>产品 / 型号</th><th class="col-status">数量</th><th>负责人</th><th class="col-date">日期</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentTasks" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td>
                <router-link v-if="row.contract_id" :to="`/contract/${row.contract_id}`">{{ row.plan_number }}</router-link>
                <span v-else>{{ row.plan_number }}</span>
              </td>
              <td :title="`${row.productcategory_name} / ${row.product_model}`">{{ row.productcategory_name || '—' }} / {{ row.product_model || '—' }}</td>
              <td>{{ row.quantity }}</td>
              <td>{{ row.production_man_name }}</td>
              <td>{{ row.date }}</td>
            </tr>
            <tr v-if="!recentTasks.length"><td colspan="6" class="empty">暂无派任务单</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('shipping_docs') && recentShippingDocs.length">
        <div class="panel-heading"><el-icon><Van /></el-icon><span>最新发货资料</span><span class="panel-count" v-if="recentShippingDocs.length">{{ recentShippingDocs.length }}</span><router-link to="/shipping-docs" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-contract">项目</th><th class="col-customer">客户</th><th>型号</th><th class="col-code">订单号</th><th class="col-date">出厂日期</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentShippingDocs" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td>{{ row.plan_number }}</td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td :title="row.product_model">{{ row.product_model }}</td>
              <td :title="row.order_number">{{ row.order_number || '—' }}</td>
              <td>{{ row.factory_date || '—' }}</td>
            </tr>
            <tr v-if="!recentShippingDocs.length"><td colspan="6" class="empty">暂无发货资料</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('project_file') && recentProjectDocuments.length">
        <div class="panel-heading"><el-icon><Upload /></el-icon><span>最新项目资料</span><span class="panel-count" v-if="recentProjectDocuments.length">{{ recentProjectDocuments.length }}</span><router-link to="/contract-file" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th>文件名</th><th class="col-contract">合同</th><th class="col-customer">客户</th><th class="col-date">更新时间</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentProjectDocuments" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.filename">
                <router-link v-if="row.contract_id" :to="`/contract-file?contract=${row.contract_id}`">{{ row.filename }}</router-link>
                <span v-else>{{ row.filename }}</span>
              </td>
              <td>{{ row.contract_number || '—' }}</td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td>{{ row.mtime || '—' }}</td>
            </tr>
            <tr v-if="!recentProjectDocuments.length"><td colspan="5" class="empty">暂无项目资料</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('service') && recentServices.length">
        <div class="panel-heading"><el-icon><PhoneFilled /></el-icon><span>最新售后服务</span><span class="panel-count" v-if="recentServices.length">{{ recentServices.length }}</span><router-link to="/service" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-customer">客户</th><th class="col-code">维修编号</th><th class="col-code">型号</th><th class="col-date">接收日期</th><th class="col-status">状态</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentServices" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td><router-link :to="`/service`">{{ row.service_number }}</router-link></td>
              <td :title="row.product_model">{{ row.product_model }}</td>
              <td>{{ row.date }}</td>
              <td><span class="status-pill" :class="warrantyClass(row.warranty_end)">{{ row.warranty_end_display }}</span></td>
            </tr>
            <tr v-if="!recentServices.length"><td colspan="6" class="empty">暂无售后服务数据</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('servicedetail') && recentServiceDetails.length">
        <div class="panel-heading"><el-icon><Setting /></el-icon><span>最新维修记录</span><span class="panel-count" v-if="recentServiceDetails.length">{{ recentServiceDetails.length }}</span><router-link to="/servicedetail" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-customer">客户</th><th class="col-code">维修编号</th><th class="col-code">型号</th><th>维修人</th><th class="col-date">完成时间</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentServiceDetails" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td><router-link :to="`/servicedetail`">{{ row.service_number }}</router-link></td>
              <td :title="row.product_model">{{ row.product_model }}</td>
              <td>{{ row.repairman_name }}</td>
              <td>{{ row.repair_date }}</td>
            </tr>
            <tr v-if="!recentServiceDetails.length"><td colspan="6" class="empty">暂无维修记录</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('return_product') && recentReturnProducts.length">
        <div class="panel-heading"><el-icon><RefreshLeft /></el-icon><span>最新售后返件</span><span class="panel-count" v-if="recentReturnProducts.length">{{ recentReturnProducts.length }}</span><router-link to="/return-product" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-customer">客户</th><th class="col-code">维修编号</th><th>发货人</th><th class="col-date">发货时间</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentReturnProducts" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td><router-link :to="`/return-product`">{{ row.service_number }}</router-link></td>
              <td>{{ row.user_name }}</td>
              <td>{{ row.date }}</td>
            </tr>
            <tr v-if="!recentReturnProducts.length"><td colspan="5" class="empty">暂无售后返件数据</td></tr>
          </tbody>
        </table></div>
      </div>
      <div class="panel home-table" v-if="canSee('flow_out') && recentFlowOuts.length">
        <div class="panel-heading"><el-icon><Van /></el-icon><span>最新寄给客户</span><span class="panel-count" v-if="recentFlowOuts.length">{{ recentFlowOuts.length }}</span><router-link to="/flow/out" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-code">流转编号</th><th class="col-customer">客户</th><th class="col-code">产品序列号</th><th class="col-date">寄出日期</th><th class="col-status">状态</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentFlowOuts" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td><router-link to="/flow/out">{{ row.flow_number }}</router-link></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td :title="row.archive_serial">{{ row.archive_serial }}</td>
              <td>{{ row.ship_date }}</td>
              <td><span class="status-pill" :class="row.status === 1 ? 'warning' : 'success'">{{ row.status_display }}</span></td>
            </tr>
            <tr v-if="!recentFlowOuts.length"><td colspan="6" class="empty">暂无寄出记录</td></tr>
          </tbody>
        </table></div>
      </div>

      <div class="panel home-table" v-if="canSee('flow_return') && recentFlowReturns.length">
        <div class="panel-heading"><el-icon><RefreshLeft /></el-icon><span>最新客户返回</span><span class="panel-count" v-if="recentFlowReturns.length">{{ recentFlowReturns.length }}</span><router-link to="/flow/return" class="see-all">查看全部</router-link></div>
        <div class="table-wrap"><table class="table">
          <thead><tr><th class="col-index">#</th><th class="col-code">流转编号</th><th class="col-customer">客户</th><th class="col-code">产品序列号</th><th class="col-date">返回日期</th><th class="col-status">返回后状态</th></tr></thead>
          <tbody>
            <tr v-for="(row, i) in recentFlowReturns" :key="row.id">
              <td class="col-index"><span class="rank">{{ i + 1 }}</span></td>
              <td><router-link to="/flow/return">{{ row.flow_number }}</router-link></td>
              <td :title="row.customer_name">{{ row.customer_name }}</td>
              <td :title="row.archive_serial">{{ row.archive_serial }}</td>
              <td>{{ row.actual_return_date }}</td>
              <td><span class="status-pill" :class="row.result_status_display === '维修中' ? 'warning' : 'success'">{{ row.result_status_display }}</span></td>
            </tr>
            <tr v-if="!recentFlowReturns.length"><td colspan="6" class="empty">暂无返回记录</td></tr>
          </tbody>
        </table></div>
      </div>
      <div class="panel home-empty" v-if="!hasActivityData">
        <div class="empty">暂无可显示的业务动态</div>
      </div>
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

// 无权限的模块既不显示卡片也不显示表格，与后端门控保持一致
const canSee = (key) => visible.value[key] !== false
const hasActivityData = computed(() => [
  ['contract', recentContracts],
  ['quotation', recentQuotations],
  ['collection', recentCollections],
  ['invoice', recentInvoices],
  ['plan', upcomingPlans],
  ['task', recentTasks],
  ['shipping_docs', recentShippingDocs],
  ['project_file', recentProjectDocuments],
  ['service', recentServices],
  ['servicedetail', recentServiceDetails],
  ['return_product', recentReturnProducts],
  ['flow_out', recentFlowOuts],
  ['flow_return', recentFlowReturns],
].some(([key, rows]) => canSee(key) && rows.value.length))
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

const statusClass = (val) => val === 2 ? 'warning' : val === 3 ? 'success' : ''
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

/* ── 业务动态列表 ── */
.home-lists {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: start; gap: 18px; margin-bottom: 18px;
}
.home-table {
  border-radius: var(--radius-lg); background: var(--bg-card);
  border: 1px solid var(--border); overflow: hidden; box-shadow: var(--shadow-sm);
}
.home-empty { grid-column: 1 / -1; }
.home-table .panel-heading { gap: 7px; padding: 10px 16px; }
.home-table .panel-heading .el-icon {
  padding: 4px; border-radius: 6px; background: var(--navy-50); box-sizing: content-box;
}
.panel-count {
  display: inline-flex; align-items: center; justify-content: center;
  min-width: 18px; height: 18px; padding: 0 5px; border-radius: 999px;
  background: var(--navy-50); color: var(--navy-500);
  font-size: 10px; font-weight: 700; line-height: 1;
}
.home-table .panel-heading .see-all {
  margin-left: auto; display: inline-flex; align-items: center; gap: 2px;
  font-size: 11.5px;
}
.home-table .panel-heading .see-all::after { content: '›'; font-size: 14px; line-height: 1; }

.table-wrap { width: 100%; overflow-x: auto; }
.table-wrap::-webkit-scrollbar { height: 6px; }
.table-wrap::-webkit-scrollbar-thumb { border-radius: 999px; background: var(--border-bright); }
.table-wrap::-webkit-scrollbar-track { background: transparent; }
.home-table .table { table-layout: fixed; width: 100%; border-collapse: collapse; margin: 0; }
.home-table .table thead th {
  height: 32px; padding: 0 12px; box-sizing: border-box;
  background: var(--bg-subtle); color: var(--text-sub);
  font-size: 11.5px; font-weight: 620; text-align: left; letter-spacing: .2px;
  border-bottom: 1px solid var(--border-soft); vertical-align: middle;
}
.home-table .table tbody td {
  height: 44px; padding: 0 12px; box-sizing: border-box;
  vertical-align: middle; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  border-bottom: 1px solid var(--border-soft);
  color: var(--text-main); font-size: 12.5px;
  transition: background var(--dur) var(--ease);
}
.home-table .table tbody tr:last-child td { border-bottom: none; }
.home-table .table tbody tr:hover td { background: var(--navy-50); }
.home-table .table thead th.col-amount,
.home-table .table tbody td.col-amount,
.home-table .table tbody td.amount-cell { text-align: right; }
.home-table .table thead th.col-status,
.home-table .table tbody td.col-status { text-align: center; }

/* 只固定窄列，剩余宽度给合同/客户/型号等宽列 */
.col-date { width: 112px; }
.col-amount { width: 110px; }
.col-status { width: 100px; }
.home-table .table thead th.col-index,
.home-table .table tbody td.col-index {
  width: 34px !important; padding: 0 !important; text-align: center;
  color: var(--text-dim); font-variant-numeric: tabular-nums; font-size: 11.5px;
}
.col-index span.rank {
  display: inline-flex; align-items: center; justify-content: center;
  width: 18px; height: 18px; border-radius: 5px;
  background: var(--bg-subtle); color: var(--text-dim);
  font-size: 11px; font-weight: 600; line-height: 1;
}
.home-table tbody tr:hover .col-index span.rank { background: #fff; color: var(--navy-600); }
.amount-cell {
  font-variant-numeric: tabular-nums; color: var(--navy-600); font-weight: 600;
}
.home-table a { color: var(--navy-500); text-decoration: none; }
.home-table a:hover { text-decoration: underline; }

/* 逾期：交货日期已过还没完工，用红色左缘提示，不整行染色 */
.home-table tbody tr.is-overdue td:first-child { box-shadow: inset 2px 0 0 #e57373; }
.home-table tbody td.overdue-date { color: #c62828; font-weight: 600; }

.home-table .table tbody td.empty {
  height: 44px; padding: 0 12px; text-align: center;
  color: var(--text-dim); font-size: 12px;
}

.empty { padding: 24px 0; text-align: center; color: var(--text-dim); white-space: normal; font-size: 13px; }
.status-pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 1px 9px; border-radius: 999px; font-size: 11px; font-weight: 600;
  background: var(--navy-50); color: var(--navy-600);
}
.status-pill::before {
  content: ''; width: 5px; height: 5px; border-radius: 50%;
  background: currentColor; opacity: .75; flex: none;
}
.status-pill.warning { background: #fff7ed; color: #b45309; }
.status-pill.danger { background: #fef2f2; color: #b91c1c; }
.status-pill.success { background: #eef3f8; color: var(--navy-700); }
@media (max-width: 1240px) {
  .home-lists { grid-template-columns: 1fr; }
}
@media (max-width: 1200px) {
  .chart-grid { grid-template-columns: repeat(2, minmax(0,1fr)); }
}
@media (max-width: 991px) {
  .chart-grid { grid-template-columns: 1fr; }
  .chart-span-2 { grid-column: span 1; }
  .chart-pair { grid-template-columns: 1fr; }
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
  .home-lists { gap: 14px; }
  .home-table .panel-heading { padding: 9px 12px; }
  .home-table .table { min-width: 520px; }
  .home-table .table thead th,
  .home-table .table tbody td { padding-left: 10px; padding-right: 10px; }
}
@media (max-width: 480px) {
  .menu-group-links { grid-template-columns: 1fr; }
  .home-table .table { min-width: 480px; }
  .home-table .panel-heading { font-size: 12.5px; }
}
</style>
