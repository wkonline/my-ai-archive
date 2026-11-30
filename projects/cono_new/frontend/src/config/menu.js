// 侧边栏菜单定义与入口权限码，供 AppLayout 渲染菜单使用。
import {
  Document, Money, List, Calendar, TrendCharts, Upload, Postcard, Van,
  Tools, Setting, RefreshLeft, Switch, Files, Goods, OfficeBuilding, Box,
  User, InfoFilled, Key,
} from '@element-plus/icons-vue'

// 菜单入口所需权限码（与老版 MENU_PERMISSIONS 一致）
export const MENU_PERM = {
  '/contract': ['contract_list'],
  '/service': ['service_list'],
  '/collection': ['collection_list'],
  '/invoice': ['invoice_list'],
  '/plan': ['plan_list'],
  '/delivery': ['delivery_list'],
  '/customer': ['customer_list'],
  '/product-category': ['productcategory_list'],
  '/product': ['product_list'],
  '/servicedetail': ['servicedetail_list'],
  '/return-product': ['return_product_list'],
  '/flow/archive': ['flow_archive_list', 'flow_out_list', 'flow_return_list'],
  '/task': ['task_list'],
  '/product-label': ['productlabel_list'],
  '/contract-file': ['contract_file_list'],
  '/warehouse': ['warehouse_list'],
  '/department': ['department_list'],
  '/user': ['user_list'],
  '/accounts': ['chart_list', 'chart_bar', 'chart_bar2', 'chart_pie', 'chart_line', 'highcharts'],
  '/system-setting': ['systemsetting_show'],
  '/backup': ['backup_database', 'restore_database'],
  '/log': ['get_log'],
  '/company': ['company_show'],
  '/account-vault': ['account_vault_list'],
  '/auth/role': ['auth_role_list', 'auth_user_permission'],
  '/announcement': ['announcement_list', 'announcement_add', 'announcement_edit'],
}

// 侧边栏菜单定义（标题与路由权限一一对应）
export const SIDEBAR_ITEMS = [
  { path: '/contract', title: '合同管理', icon: Document },
  { path: '/invoice', title: '发票登记', icon: List },
  { path: '/collection', title: '回款登记', icon: Money },
  { path: '/accounts', title: '应收应付', icon: TrendCharts },
  { path: '/plan', title: '生产计划', icon: Calendar },
  { path: '/contract-file', title: '资料上传', icon: Upload },
  { path: '/task', title: '派任务单', icon: Calendar },
  { path: '/product-label', title: '产品铭牌', icon: Postcard },
  { path: '/delivery', title: '发货信息', icon: Van },
  { path: '/service', title: '售后服务', icon: Tools },
  { path: '/servicedetail', title: '维修服务', icon: Setting },
  { path: '/return-product', title: '售后返件', icon: RefreshLeft },
  { path: '/flow/archive', title: '售后流转', icon: Switch },
  { path: '/product-category', title: '产品分类', icon: Files },
  { path: '/product', title: '产品管理', icon: Goods, divider: true },
  { path: '/department', title: '部门管理', icon: OfficeBuilding },
  { path: '/warehouse', title: '仓库管理', icon: Box },
  { path: '/customer', title: '客户管理', icon: User },
  { path: '/company', title: '公司信息', icon: InfoFilled },
  {
    path: '/system-setting',
    title: '系统设置',
    icon: Setting,
    children: [
      // menuTitle 是后端 CONO_MENU 里登记的名字，与显示名可能不同：
      // 角色按后端菜单标题授权，校验要用 menuTitle，显示才用 title。
      { path: '/system-setting', title: '基本设置', menuTitle: '系统设置' },
      { path: '/log', title: '操作日志' },
      { path: '/backup', title: '数据备份' },
      { path: '/user', title: '用户管理' },
      { path: '/auth/role', title: '权限管理' },
      { path: '/announcement', title: '公告管理' },
    ],
  },
  { path: '/account-vault', title: '账号密码', icon: Key },
]
