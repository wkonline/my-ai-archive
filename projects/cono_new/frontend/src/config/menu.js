// 侧边栏菜单定义与入口权限码，供 AppLayout 渲染菜单使用。
import {
  Document, Money, List, Calendar, TrendCharts, Upload, Postcard, Van,
  Tools, Setting, RefreshLeft, Switch, Files, Goods, OfficeBuilding, Box,
  User, InfoFilled, Key, Tickets, Memo, Reading, Coin, Clock, Bell, Lock,
  UserFilled, Monitor, Menu as MenuIcon, Connection,
} from '@element-plus/icons-vue'

// 菜单入口所需权限码（与老版 MENU_PERMISSIONS 一致）
export const MENU_PERM = {
  '/contract': ['contract_list'],
  '/quotation': ['quotation_list'],
  '/service': ['service_list'],
  '/collection': ['collection_list'],
  '/invoice': ['invoice_list'],
  '/plan': ['plan_list'],
  '/project-progress': ['plan_list'],
  '/delivery': ['delivery_list'],
  '/customer': ['customer_list'],
  '/product': ['product_list', 'productcategory_list'],
  '/power-model': ['power_model_list', 'power_model_generate', 'power_config_view'],
  '/servicedetail': ['servicedetail_list'],
  '/return-product': ['return_product_list'],
  '/flow/archive': ['flow_archive_list', 'flow_out_list', 'flow_return_list'],
  '/task': ['task_list'],
  '/product-label': ['productlabel_list'],
  '/shipping-docs': ['projectnameplate_list'],
  '/contract-file': ['project_file_list'],
  '/warehouse': ['warehouse_list'],
  '/department': ['department_list'],
  '/user': ['user_list'],
  '/accounts': ['chart_list', 'chart_bar', 'chart_bar2', 'chart_pie', 'chart_line', 'highcharts'],
  '/system-setting': ['systemsetting_show'],
  '/menu-columns': ['systemsetting_edit'],
  '/backup': ['backup_database', 'restore_database'],
  '/database': ['backup_database', 'restore_database'],
  '/log': ['get_log'],
  '/company': ['company_show'],
  '/account-vault': ['account_vault_list'],
  '/api-management': ['api_management_list'],
  '/auth/role': ['auth_role_list', 'auth_user_permission'],
  '/announcement': ['announcement_list', 'announcement_add', 'announcement_edit'],
}

// 旧角色菜单可能仍保存着被合并前的栏目名，访问合并后的入口时按别名放行。
export const MENU_TITLE_ALIASES = {
  '/product': ['产品管理', '产品分类'],
}

// 侧边栏菜单定义（标题与路由权限一一对应）
// 分组名沿用后端 cono/tools/auth_profile.py 的 MENU_GROUPS，管理员在「权限管理」
// 页勾选时看到的分栏与侧边栏一致。父级 path 用 group:xxx，不参与路由跳转，
// 只作为 el-sub-menu 的 index，避免与子项 path 撞车。
// menuTitle 是后端 CONO_MENU 里登记的名字，与显示名可能不同：
// 角色按后端菜单标题授权，校验要用 menuTitle，显示才用 title。
export const SIDEBAR_ITEMS = [
  {
    path: 'group:business',
    title: '业务单据',
    icon: Tickets,
    children: [
      { path: '/contract', title: '合同管理', icon: Document },
      { path: '/quotation', title: '产品报价单', icon: Document },
      { path: '/collection', title: '回款登记', icon: Money },
      { path: '/invoice', title: '发票登记', icon: List },
      { path: '/accounts', title: '应收应付', icon: TrendCharts },
    ],
  },
  {
    path: 'group:production',
    title: '生产交付',
    icon: Memo,
    children: [
      { path: '/plan', title: '生产计划', icon: Calendar },
      { path: '/project-progress', title: '项目进度', icon: TrendCharts },
      { path: '/task', title: '派任务单', icon: Postcard },
      { path: '/contract-file', title: '项目资料', icon: Upload },
      { path: '/delivery', title: '发货信息', icon: Van },
      { path: '/shipping-docs', title: '发货资料', icon: Van },
    ],
  },
  {
    path: 'group:service',
    title: '售后服务',
    icon: Tools,
    children: [
      { path: '/service', title: '售后服务', icon: Tools },
      { path: '/servicedetail', title: '维修服务', icon: Setting },
      { path: '/return-product', title: '售后返件', icon: RefreshLeft },
      { path: '/flow/archive', title: '售后流转', icon: Switch },
    ],
  },
  {
    path: 'group:master',
    title: '基础资料',
    icon: Files,
    children: [
      { path: '/customer', title: '客户管理', icon: User },
      { path: '/product', title: '产品管理', icon: Goods },
      { path: '/product-label', title: '产品铭牌', icon: Reading },
      { path: '/power-model', title: '电源型号选型', icon: Monitor },
      { path: '/warehouse', title: '仓库管理', icon: Box },
      { path: '/department', title: '部门管理', icon: OfficeBuilding },
      { path: '/company', title: '公司信息', icon: InfoFilled },
    ],
  },
  {
    path: 'group:system',
    title: '系统设置',
    icon: Setting,
    children: [
      { path: '/system-setting', title: '基本设置', menuTitle: '系统设置', icon: Setting },
      { path: '/menu-columns', title: '栏目管理', icon: MenuIcon },
      { path: '/user', title: '用户管理', icon: UserFilled },
      { path: '/auth/role', title: '权限管理', icon: Lock },
      { path: '/announcement', title: '公告管理', icon: Bell },
      { path: '/log', title: '操作日志', icon: Clock },
      { path: '/database', title: '数据库管理', menuTitle: '数据备份', icon: Coin },
      { path: '/account-vault', title: '账号密码', icon: Key },
      { path: '/api-management', title: 'API管理', icon: Connection },
    ],
  },
]


// 把后端保存的栏目名称/顺序/显示状态合并到静态菜单定义上。
// 静态菜单仍是路由、图标和权限码的唯一来源；配置只覆盖 title/sort/is_visible。
export function applyMenuColumns(items, rows) {
  const byPath = new Map((rows || []).map(row => [row.path, row]))
  const walk = (list) => {
    const out = []
    list.forEach((item, index) => {
      const config = byPath.get(item.path)
      if (config && config.is_visible === false) return
      const children = item.children ? walk(item.children) : undefined
      if (item.children && (!children || !children.length)) return
      out.push({
        ...item,
        title: (config?.title || '').trim() || item.title,
        // 权限校验始终使用后端 CONO_MENU 的原始标题，改名不影响角色授权。
        menuTitle: item.menuTitle || item.title,
        sort: config?.sort ?? (index + 1) * 10,
        children,
      })
    })
    return out.sort((a, b) => (a.sort ?? 0) - (b.sort ?? 0))
  }
  return walk(items)
}
