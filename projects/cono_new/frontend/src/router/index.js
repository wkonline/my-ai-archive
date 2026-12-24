import { createRouter, createWebHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useSystemSettingStore } from '../stores/systemSetting'
import { useUserStore } from '../stores/user'
import request from '../api/request'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/login/Login.vue'),
  },
  {
    path: '/maintenance',
    name: 'Maintenance',
    component: () => import('../views/Maintenance.vue'),
  },
  {
    path: '/',
    component: () => import('../views/layout/AppLayout.vue'),
    children: [
      { path: '', name: 'Home', component: () => import('../views/Home.vue'), meta: { title: '首页' } },
      { path: 'contract', name: 'Contract', component: () => import('../views/contract/ContractList.vue'), meta: { title: '合同管理' } },
      { path: 'contract-product', name: 'ContractProduct', component: () => import('../views/contract/ContractProductList.vue'), meta: { title: '合同产品展示' } },
      { path: 'contract/new', name: 'ContractNew', component: () => import('../views/contract/ContractForm.vue'), meta: { title: '新增合同' } },
      { path: 'contract/edit/:id', name: 'ContractEdit', component: () => import('../views/contract/ContractForm.vue'), meta: { title: '编辑合同' } },
      { path: 'contract/:id', name: 'ContractDetail', component: () => import('../views/contract/ContractDetail.vue'), meta: { title: '合同详情' } },
      { path: 'quotation', name: 'Quotation', component: () => import('../views/quotation/QuotationList.vue'), meta: { title: '产品报价单' } },
      { path: 'quotation/new', name: 'QuotationNew', component: () => import('../views/quotation/QuotationForm.vue'), meta: { title: '新增产品报价单' } },
      { path: 'quotation/edit/:id', name: 'QuotationEdit', component: () => import('../views/quotation/QuotationForm.vue'), meta: { title: '编辑产品报价单' } },
      { path: 'service', name: 'Service', component: () => import('../views/service/ServiceList.vue'), meta: { title: '售后服务' } },
      { path: 'service/new', name: 'ServiceNew', component: () => import('../views/service/ServiceForm.vue'), meta: { title: '新增售后' } },
      { path: 'service/edit/:id', name: 'ServiceEdit', component: () => import('../views/service/ServiceForm.vue'), meta: { title: '编辑售后' } },
      { path: 'collection', name: 'Collection', component: () => import('../views/collection/CollectionList.vue'), meta: { title: '回款登记' } },
      { path: 'collection/new', name: 'CollectionNew', component: () => import('../views/collection/CollectionForm.vue'), meta: { title: '新增回款' } },
      { path: 'collection/edit/:id', name: 'CollectionEdit', component: () => import('../views/collection/CollectionForm.vue'), meta: { title: '编辑回款' } },
      { path: 'invoice', name: 'Invoice', component: () => import('../views/invoice/InvoiceList.vue'), meta: { title: '发票登记' } },
      { path: 'invoice/new', name: 'InvoiceNew', component: () => import('../views/invoice/InvoiceForm.vue'), meta: { title: '新增发票' } },
      { path: 'invoice/edit/:id', name: 'InvoiceEdit', component: () => import('../views/invoice/InvoiceForm.vue'), meta: { title: '编辑发票' } },
      { path: 'plan', name: 'Plan', component: () => import('../views/system/PlanList.vue'), meta: { title: '生产计划' } },
      { path: 'plan/new', name: 'PlanNew', component: () => import('../views/system/PlanForm.vue'), meta: { title: '新增生产计划' } },
      { path: 'plan/edit/:id', name: 'PlanEdit', component: () => import('../views/system/PlanForm.vue'), meta: { title: '编辑生产计划' } },
      { path: 'plan/edit-project', name: 'PlanProjectEdit', component: () => import('../views/system/PlanForm.vue'), meta: { title: '编辑项目生产计划' } },
      { path: 'project-progress', name: 'ProjectProgress', component: () => import('../views/system/ProjectProgressList.vue'), meta: { title: '项目进度' } },
      { path: 'task', name: 'Task', component: () => import('../views/system/TaskList.vue'), meta: { title: '派任务单' } },
      { path: 'task/new', name: 'TaskNew', component: () => import('../views/system/TaskForm.vue'), meta: { title: '新派任务单' } },
      { path: 'task/edit/:id', name: 'TaskEdit', component: () => import('../views/system/TaskForm.vue'), meta: { title: '编辑任务单' } },
      { path: 'product-label', name: 'ProductLabel', component: () => import('../views/system/LabelList.vue'), meta: { title: '产品铭牌' } },
      { path: 'product-label/new', name: 'ProductLabelNew', component: () => import('../views/system/LabelForm.vue'), meta: { title: '新增产品铭牌' } },
      { path: 'product-label/edit/:id', name: 'ProductLabelEdit', component: () => import('../views/system/LabelForm.vue'), meta: { title: '编辑产品铭牌' } },
      { path: 'shipping-docs', name: 'ShippingDocs', component: () => import('../views/system/shipping/ProjectNameplateList.vue'), meta: { title: '发货资料' } },
      { path: 'shipping-docs/new', name: 'ShippingDocsNew', component: () => import('../views/system/shipping/ProjectNameplateForm.vue'), meta: { title: '新增项目铭牌' } },
      { path: 'shipping-docs/edit/:id', name: 'ShippingDocsEdit', component: () => import('../views/system/shipping/ProjectNameplateForm.vue'), meta: { title: '编辑项目铭牌' } },
      { path: 'contract-file', name: 'ContractFile', component: () => import('../views/system/ProjectFileManager.vue'), meta: { title: '项目资料' } },
      { path: 'delivery', name: 'Delivery', component: () => import('../views/system/DeliveryList.vue'), meta: { title: '发货信息' } },
      { path: 'delivery/new', name: 'DeliveryNew', component: () => import('../views/system/DeliveryForm.vue'), meta: { title: '新增发货单' } },
      { path: 'delivery/edit/:id', name: 'DeliveryEdit', component: () => import('../views/system/DeliveryForm.vue'), meta: { title: '编辑发货单' } },
      { path: 'warehouse', name: 'Warehouse', component: () => import('../views/system/WarehouseList.vue'), meta: { title: '仓库管理' } },
      { path: 'warehouse/new', name: 'WarehouseNew', component: () => import('../views/system/WarehouseForm.vue'), meta: { title: '新增仓库' } },
      { path: 'warehouse/edit/:id', name: 'WarehouseEdit', component: () => import('../views/system/WarehouseForm.vue'), meta: { title: '编辑仓库' } },
      { path: 'department', name: 'Department', component: () => import('../views/system/DepartmentList.vue'), meta: { title: '部门管理' } },
      { path: 'department/new', name: 'DepartmentNew', component: () => import('../views/system/DepartmentForm.vue'), meta: { title: '新增部门' } },
      { path: 'department/edit/:id', name: 'DepartmentEdit', component: () => import('../views/system/DepartmentForm.vue'), meta: { title: '编辑部门' } },
      { path: 'user', name: 'User', component: () => import('../views/system/UserList.vue'), meta: { title: '用户管理' } },
      { path: 'user/new', name: 'UserNew', component: () => import('../views/system/UserForm.vue'), meta: { title: '新增用户' } },
      { path: 'user/edit/:id', name: 'UserEdit', component: () => import('../views/system/UserForm.vue'), meta: { title: '编辑用户' } },
      { path: 'user/permission/:id', name: 'UserPermission', component: () => import('../views/system/UserPermission.vue'), meta: { title: '用户权限管理' } },
      { path: 'user/me', name: 'UserProfile', component: () => import('../views/system/ProfileView.vue'), meta: { title: '我的资料' } },
      { path: 'user/profile/edit', name: 'ProfileEdit', component: () => import('../views/system/ProfileEdit.vue'), meta: { title: '修改资料' } },
      { path: 'user/profile/password', name: 'PasswordChange', component: () => import('../views/system/PasswordChange.vue'), meta: { title: '修改密码' } },
      { path: 'customer', name: 'Customer', component: () => import('../views/system/CustomerList.vue'), meta: { title: '客户管理' } },
      { path: 'customer/new', name: 'CustomerNew', component: () => import('../views/system/CustomerForm.vue'), meta: { title: '新增客户' } },
      { path: 'customer/edit/:id', name: 'CustomerEdit', component: () => import('../views/system/CustomerForm.vue'), meta: { title: '编辑客户' } },
      { path: 'product-category', name: 'ProductCategory', component: () => import('../views/system/CategoryList.vue'), meta: { title: '产品分类' } },
      { path: 'product-category/new', name: 'ProductCategoryNew', component: () => import('../views/system/CategoryForm.vue'), meta: { title: '新增产品分类' } },
      { path: 'product-category/edit/:id', name: 'ProductCategoryEdit', component: () => import('../views/system/CategoryForm.vue'), meta: { title: '编辑产品分类' } },
      { path: 'product', name: 'Product', component: () => import('../views/system/ProductList.vue'), meta: { title: '产品管理' } },
      { path: 'product/new', name: 'ProductNew', component: () => import('../views/system/ProductForm.vue'), meta: { title: '新增产品' } },
      { path: 'product/edit/:id', name: 'ProductEdit', component: () => import('../views/system/ProductForm.vue'), meta: { title: '编辑产品' } },
      { path: 'power-model', name: 'PowerModel', component: () => import('../views/power/PowerModelView.vue'), meta: { title: '电源型号选型' } },
      { path: 'power-model/history', name: 'PowerModelHistory', component: () => import('../views/power/PowerModelHistory.vue'), meta: { title: '电源型号历史' } },
      { path: 'power-model/config', name: 'PowerModelConfig', component: () => import('../views/power/PowerModelConfig.vue'), meta: { title: '电源型号规则配置' } },
      { path: 'servicedetail', name: 'ServiceDetail', component: () => import('../views/service2/ServiceDetailView.vue'), meta: { title: '维修服务' } },
      { path: 'servicedetail/new', name: 'ServiceDetailNew', component: () => import('../views/service2/ServiceDetailForm.vue'), meta: { title: '新增维修记录' } },
      { path: 'servicedetail/edit/:id', name: 'ServiceDetailEdit', component: () => import('../views/service2/ServiceDetailForm.vue'), meta: { title: '编辑维修记录' } },
      { path: 'return-product', name: 'ReturnProduct', component: () => import('../views/service2/ReturnProductView.vue'), meta: { title: '售后返件' } },
      { path: 'return-product/new', name: 'ReturnProductNew', component: () => import('../views/service2/ReturnProductForm.vue'), meta: { title: '新增返件' } },
      { path: 'return-product/edit/:id', name: 'ReturnProductEdit', component: () => import('../views/service2/ReturnProductForm.vue'), meta: { title: '编辑返件' } },
      { path: 'flow/archive', name: 'FlowArchive', component: () => import('../views/flow/ArchiveList.vue'), meta: { title: '产品档案' } },
      { path: 'flow/archive/new', name: 'FlowArchiveNew', component: () => import('../views/flow/ArchiveForm.vue'), meta: { title: '新增产品档案' } },
      { path: 'flow/archive/edit/:id', name: 'FlowArchiveEdit', component: () => import('../views/flow/ArchiveForm.vue'), meta: { title: '编辑产品档案' } },
      { path: 'flow/out', name: 'FlowOut', component: () => import('../views/flow/FlowOutList.vue'), meta: { title: '寄给客户登记' } },
      { path: 'flow/out/new', name: 'FlowOutNew', component: () => import('../views/flow/FlowOutForm.vue'), meta: { title: '寄给客户登记' } },
      { path: 'flow/out/edit/:id', name: 'FlowOutEdit', component: () => import('../views/flow/FlowOutForm.vue'), meta: { title: '编辑寄出登记' } },
      { path: 'flow/return', name: 'FlowReturn', component: () => import('../views/flow/FlowReturnList.vue'), meta: { title: '客户返回登记' } },
      { path: 'flow/return/new', name: 'FlowReturnNew', component: () => import('../views/flow/FlowReturnForm.vue'), meta: { title: '客户返回登记' } },
      { path: 'accounts', name: 'Accounts', component: () => import('../views/system/ChartView.vue'), meta: { title: '应收应付' } },
      { path: 'chart', redirect: '/accounts' },
      { path: 'database', name: 'Database', component: () => import('../views/system/BackupView.vue'), meta: { title: '数据库管理' } },
      { path: 'backup', redirect: '/database' },
      { path: 'log', name: 'Log', component: () => import('../views/system/LogList.vue'), meta: { title: '操作日志' } },
      { path: 'company', name: 'Company', component: () => import('../views/system/CompanyView.vue'), meta: { title: '公司信息' } },
      { path: 'system-setting', name: 'SystemSetting', component: () => import('../views/system/SystemSettingView.vue'), meta: { title: '系统设置' } },
      { path: 'menu-columns', name: 'MenuColumns', component: () => import('../views/system/MenuColumnList.vue'), meta: { title: '栏目管理' } },
      { path: 'account-vault', name: 'AccountVault', component: () => import('../views/system/VaultList.vue'), meta: { title: '账号密码' } },
      { path: 'account-vault/new', name: 'AccountVaultNew', component: () => import('../views/system/VaultForm.vue'), meta: { title: '新增账号密码' } },
      { path: 'account-vault/edit/:id', name: 'AccountVaultEdit', component: () => import('../views/system/VaultForm.vue'), meta: { title: '编辑账号密码' } },
      { path: 'api-management', name: 'ApiManagement', component: () => import('../views/system/ApiManagementList.vue'), meta: { title: 'API管理' } },
      { path: 'auth/role', name: 'Role', component: () => import('../views/system/RoleView.vue'), meta: { title: '权限管理' } },
      { path: 'announcement', name: 'Announcement', component: () => import('../views/system/AnnouncementList.vue'), meta: { title: '公告管理' } },
      { path: 'auth/role/new', name: 'RoleNew', component: () => import('../views/system/RoleForm.vue'), meta: { title: '新增角色' } },
      { path: 'auth/role/edit/:id', name: 'RoleEdit', component: () => import('../views/system/RoleForm.vue'), meta: { title: '编辑角色' } },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

const PUBLIC_PATHS = new Set(['/login', '/maintenance'])

function isTokenExpired() {
  const prefix = 'token_expiry_'
  const storage = localStorage.getItem('access_token') ? localStorage : sessionStorage
  const expiry = storage.getItem(prefix + 'access_token')
  if (!expiry) return false
  return Date.now() >= Number(expiry)
}

const ROUTE_PERM = {
  '/contract': ['contract_list'],
  '/quotation': ['quotation_list'],
  '/contract-product': ['contract_product', 'contract_list'],
  '/service': ['service_list'],
  '/collection': ['collection_list'],
  '/invoice': ['invoice_list'],
  '/plan': ['plan_list'],
  '/project-progress': ['plan_list'],
  '/delivery': ['delivery_list'],
  '/customer': ['customer_list'],
  '/product-category': ['productcategory_list'],
  '/product': ['product_list'],
  '/power-model': ['power_model_list', 'power_model_generate', 'power_config_view'],
  '/power-model/history': ['power_model_list'],
  '/power-model/config': ['power_config_view'],
  '/servicedetail': ['servicedetail_list'],
  '/return-product': ['return_product_list'],
  '/task': ['task_list'],
  '/product-label': ['productlabel_list'],
  '/shipping-docs': ['projectnameplate_list'],
  '/contract-file': ['project_file_list'],
  '/warehouse': ['warehouse_list'],
  '/department': ['department_list'],
  '/user': ['user_list'],
  '/user/permission': ['auth_user_permission'],
  '/accounts': ['chart_list', 'chart_bar', 'chart_bar2', 'chart_pie', 'chart_line', 'highcharts'],
  '/backup': ['backup_database', 'restore_database'],
  '/database': ['backup_database', 'restore_database'],
  '/log': ['get_log'],
  '/company': ['company_show'],
  '/system-setting': ['systemsetting_show'],
  '/menu-columns': ['systemsetting_edit'],
  '/account-vault': ['account_vault_list'],
  '/api-management': ['api_management_list'],
  '/auth/role': ['auth_role_list', 'auth_user_permission'],
  '/flow/archive': ['flow_archive_list'],
  '/flow/out': ['flow_out_list'],
  '/flow/return': ['flow_return_list'],
}
function routePermRequired(path) {
  // 用户权限页必须走 auth_user_permission，不能退回 /user 的 user_list
  return ROUTE_PERM[path.replace(/\/permission\/\d+$/, '/permission')]
    || ROUTE_PERM[path]
    || ROUTE_PERM[path.replace(/\/new$/, '')]
    || ROUTE_PERM[path.replace(/\/edit\/\d+$/, '')]
    || null
}

// 新增/编辑页除列表权限外还要动作权限，否则直接输网址或刷新页面能绕过列表按钮上的拦截。
// 权限码与后端 _perm_code_for 保持一致；只有「按 base_list 推不出来」的模块才需要覆盖。
const ACTION_PERM_OVERRIDE = {
}

function actionPermRequired(path) {
  const suffix = /\/edit\/\d+$/.test(path) ? 'edit' : /\/new$/.test(path) ? 'new' : null
  if (!suffix) return null
  const base = path.replace(/\/edit\/\d+$/, '').replace(/\/new$/, '')
  const override = ACTION_PERM_OVERRIDE[base]?.[suffix]
  if (override) return override
  const derived = (ROUTE_PERM[base] || [])
    .filter(code => code.endsWith('_list'))
    .flatMap(code => {
      const stem = code.slice(0, -'_list'.length)
      return suffix === 'new' ? [`${stem}_add`, `${stem}_create`] : [`${stem}_edit`]
    })
  return derived.length ? derived : null
}

function allowed(codes, user, perms) {
  return (user?.role || '') === 'admin' || codes.some(c => perms.includes(c))
}

// 登录后权限/菜单会缓存在 storage；管理员新增栏目或改权限后，
// 已登录用户刷新页面时应自动取最新值，不必退出重登。
let lastContextRefresh = 0
const CONTEXT_REFRESH_TTL = 30 * 1000

router.beforeEach(async (to, from, next) => {
  if (import.meta.env.DEV && new URLSearchParams(window.location.search).get('dev')) {
    next()
    return
  }
  const storage = localStorage.getItem('access_token') ? localStorage : sessionStorage
  const token = storage.getItem('access_token')
  if (!PUBLIC_PATHS.has(to.path) && (!token || isTokenExpired())) {
    if (isTokenExpired()) {
      for (const key of [
        'access_token',
        'refresh_token',
        'user_info',
        'user_permissions',
        'user_menus',
        'rememberDuration',
        'token_expiry_access_token',
        'token_expiry_refresh_token',
      ]) {
        localStorage.removeItem(key)
        sessionStorage.removeItem(key)
      }
    }
    next('/login')
    return
  }
  if (!PUBLIC_PATHS.has(to.path) && Date.now() - lastContextRefresh > CONTEXT_REFRESH_TTL) {
    try {
      await useUserStore().refreshContext()
      lastContextRefresh = Date.now()
    } catch { /* 网络异常时继续使用缓存，避免阻断页面 */ }
  }
  const required = routePermRequired(to.path)
  if (required) {
    const user = JSON.parse(storage.getItem('user_info') || 'null')
    const perms = JSON.parse(storage.getItem('user_permissions') || '[]')
    if (!allowed(required, user, perms)) {
      next('/')
      return
    }
    const actionCodes = actionPermRequired(to.path)
    if (actionCodes && actionCodes.length && !allowed(actionCodes, user, perms)) {
      ElMessage.warning('您没有该操作权限，请联系管理员')
      next('/')
      return
    }
  }
  // 列表页的每页条数来自系统设置，先进页面再拉会导致首屏按旧值请求一次。
  // 失败不影响导航，store 内部会退回兜底值。
  // 登录页没有 token，发 /system-setting/ 必然 401，交给页面自己走公开的标题接口。
  if (!PUBLIC_PATHS.has(to.path)) {
    try {
      await useSystemSettingStore().load()
    } catch { /* 忽略：设置拿不到时用兜底条数 */ }
  }
  next()
})

// 打开列表/详情页记一条“查看”日志。只在新路径打开时上报：
// 同页筛选、翻页（仅 query 变化）和登录页、日志页本身都不记。
const VIEW_LOG_SKIP = new Set(['/login', '/log'])
router.afterEach((to, from, failure) => {
  // 导航被中止（next(false)）时也会走到这里，此时用户并没有打开 to 页面，
  // 记下来会凭空多出一条「查看 X」的假记录。
  if (failure) return
  if (!to.path || VIEW_LOG_SKIP.has(to.path)) return
  // 同一路径只是 query/hash 变化（筛选、翻页）不重复记。
  // 首次进入时 from 是 START_LOCATION（matched 为空），此时即便路径同为 / 也要记。
  if (from.matched.length && to.path === from.path) return
  const storage = localStorage.getItem('access_token') ? localStorage : sessionStorage
  if (!storage.getItem('access_token')) return
  request.post('/log/page-view/', {
    path: to.path,
    title: to.meta?.title || '',
  }).catch(() => { /* 记日志失败不影响页面 */ })
})

export default router
