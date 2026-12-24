"""侧边栏栏目的初始配置。

这里只决定首次部署时的名称和顺序；管理员在「系统设置 → 栏目管理」修改后，
数据库里的值优先，不会被后续启动覆盖。路径必须与
frontend/src/config/menu.js 的 SIDEBAR_ITEMS 保持一致。
"""

MENU_COLUMN_DEFAULTS = (
    {'path': 'group:business', 'parent_path': '', 'title': '业务单据', 'sort': 10},
    {'path': '/contract', 'parent_path': 'group:business', 'title': '合同管理', 'sort': 10},
    {'path': '/quotation', 'parent_path': 'group:business', 'title': '产品报价单', 'sort': 15},
    {'path': '/collection', 'parent_path': 'group:business', 'title': '回款登记', 'sort': 20},
    {'path': '/invoice', 'parent_path': 'group:business', 'title': '发票登记', 'sort': 30},
    {'path': '/accounts', 'parent_path': 'group:business', 'title': '应收应付', 'sort': 40},

    {'path': 'group:production', 'parent_path': '', 'title': '生产交付', 'sort': 20},
    {'path': '/plan', 'parent_path': 'group:production', 'title': '生产计划', 'sort': 10},
    {'path': '/project-progress', 'parent_path': 'group:production', 'title': '项目进度', 'sort': 20},
    {'path': '/task', 'parent_path': 'group:production', 'title': '派任务单', 'sort': 30},
    {'path': '/contract-file', 'parent_path': 'group:production', 'title': '项目资料', 'sort': 40},
    {'path': '/delivery', 'parent_path': 'group:production', 'title': '发货信息', 'sort': 50},
    {'path': '/shipping-docs', 'parent_path': 'group:production', 'title': '发货资料', 'sort': 60},

    {'path': 'group:service', 'parent_path': '', 'title': '售后服务', 'sort': 30},
    {'path': '/service', 'parent_path': 'group:service', 'title': '售后服务', 'sort': 10},
    {'path': '/servicedetail', 'parent_path': 'group:service', 'title': '维修服务', 'sort': 20},
    {'path': '/return-product', 'parent_path': 'group:service', 'title': '售后返件', 'sort': 30},
    {'path': '/flow/archive', 'parent_path': 'group:service', 'title': '售后流转', 'sort': 40},

    {'path': 'group:master', 'parent_path': '', 'title': '基础资料', 'sort': 40},
    {'path': '/customer', 'parent_path': 'group:master', 'title': '客户管理', 'sort': 10},
    {'path': '/product', 'parent_path': 'group:master', 'title': '产品管理', 'sort': 20},
    {'path': '/product-label', 'parent_path': 'group:master', 'title': '产品铭牌', 'sort': 25},
    {'path': '/power-model', 'parent_path': 'group:master', 'title': '电源型号选型', 'sort': 30},
    {'path': '/product-category', 'parent_path': 'group:master', 'title': '产品分类', 'sort': 40},
    {'path': '/warehouse', 'parent_path': 'group:master', 'title': '仓库管理', 'sort': 60},
    {'path': '/department', 'parent_path': 'group:master', 'title': '部门管理', 'sort': 70},
    {'path': '/company', 'parent_path': 'group:master', 'title': '公司信息', 'sort': 80},

    {'path': 'group:system', 'parent_path': '', 'title': '系统设置', 'sort': 50},
    {'path': '/system-setting', 'parent_path': 'group:system', 'title': '基本设置', 'sort': 10},
    {'path': '/menu-columns', 'parent_path': 'group:system', 'title': '栏目管理', 'sort': 20},
    {'path': '/user', 'parent_path': 'group:system', 'title': '用户管理', 'sort': 30},
    {'path': '/auth/role', 'parent_path': 'group:system', 'title': '权限管理', 'sort': 40},
    {'path': '/announcement', 'parent_path': 'group:system', 'title': '公告管理', 'sort': 50},
    {'path': '/log', 'parent_path': 'group:system', 'title': '操作日志', 'sort': 60},
    {'path': '/database', 'parent_path': 'group:system', 'title': '数据库管理', 'sort': 70},
    {'path': '/account-vault', 'parent_path': 'group:system', 'title': '账号密码', 'sort': 80},
    {'path': '/api-management', 'parent_path': 'group:system', 'title': 'API管理', 'sort': 90},
)


def ensure_default_menu_columns():
    """补齐缺失的默认栏目，不覆盖管理员已修改的名称、排序和可见性。"""
    from api.core.models import MenuColumn

    existing = set(MenuColumn.objects.values_list('path', flat=True))
    missing = [
        MenuColumn(
            path=item['path'],
            parent_path=item['parent_path'],
            title=item['title'],
            sort=item['sort'],
            is_visible=True,
        )
        for item in MENU_COLUMN_DEFAULTS
        if item['path'] not in existing
    ]
    if missing:
        MenuColumn.objects.bulk_create(missing, ignore_conflicts=True)
