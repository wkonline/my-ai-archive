"""从 DRF 路由生成接口目录，避免页面维护一份容易过期的接口清单。"""
from django.urls import URLPattern
from rest_framework.permissions import AllowAny

from api.core.permissions import _perm_code_for

METHOD_ORDER = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
FUNCTION_METHODS = {
    'backup_list': ('GET',),
    'backup_create': ('POST',),
    'backup_restore': ('POST',),
    'backup_restore_latest': ('POST',),
    'backup_restore_status': ('GET',),
    'backup_delete': ('POST',),
    'database_info': ('GET',),
    'database_test': ('POST',),
    'database_switch': ('POST',),
}
FUNCTION_PERMISSIONS = {
    'backup_list': ['backup_database'],
    'backup_create': ['backup_database'],
    'backup_delete': ['backup_database'],
    'backup_restore': ['restore_database'],
    'backup_restore_latest': ['restore_database'],
    'backup_restore_status': ['restore_database'],
    'database_info': ['backup_database'],
    'database_test': ['backup_database'],
    'database_switch': ['systemsetting_edit'],
}
CRUD_LABELS = {
    'list': '列表',
    'create': '新增',
    'retrieve': '详情',
    'update': '更新',
    'partial_update': '部分更新',
    'destroy': '删除',
}
CRUD_DESCRIPTIONS = {
    'list': '查询{name}列表',
    'create': '新增{name}',
    'retrieve': '查看{name}详情',
    'update': '更新{name}',
    'partial_update': '更新{name}（部分字段）',
    'destroy': '删除{name}',
}
ACTION_DESCRIPTIONS = {
    'ar': '应收应付汇总',
    'available': '可选项',
    'backfill_plans': '回填关联项目',
    'batch_create': '批量新增',
    'bulk_create': '批量新增',
    'catalog': '接口目录',
    'charts': '图表统计数据',
    'check_number': '检查编号是否可用',
    'children': '子目录列表',
    'contract_items': '合同产品明细',
    'contract_products': '合同产品选项',
    'contracts': '合同选项',
    'copy': '复制记录',
    'customers': '客户选项',
    'delete_attachment': '删除附件',
    'delete_image': '删除产品图片',
    'download': '下载文件',
    'download_attachment': '下载附件',
    'export': '导出数据',
    'generate_accessory_packing': '生成附件装箱清单',
    'generate_accessory_task': '生成附件生产任务单',
    'generate_instruction': '生成生产任务单',
    'generate_pdf': '生成 PDF',
    'generate_power_packing': '生成电源装箱清单',
    'grouped': '分组列表',
    'import_excel': '批量导入',
    'knowledge': '维修知识库',
    'link_contract': '关联合同',
    'logs': '操作日志',
    'lookup': '按条件查找',
    'mark_all_read': '全部标记已读',
    'mark_read': '标记已读',
    'me': '当前用户信息',
    'mine': '我的记录',
    'next_number': '生成下一个编号',
    'options': '下拉选项',
    'order_number': '读取项目订单号',
    'page_view': '记录页面访问',
    'parse_project_parameters': '解析项目参数',
    'pending': '待处理记录',
    'pending_contracts': '待处理合同选项',
    'pending_customers': '待发货客户选项',
    'pending_products': '待排产产品选项',
    'permission': '用户权限',
    'permission_options': '权限选项',
    'preview_excel': '导入预览与校验',
    'product_power_info': '产品电源参数',
    'profile_options': '个人资料选项',
    'project_bulk_update': '批量更新项目',
    'project_detail': '项目详情',
    'project_options': '项目选项',
    'project_parameters': '项目参数',
    'reorder': '调整排序',
    'repair_form': '生成维修返件单',
    'reserve_available': '可用备货',
    'reset_password': '重置密码',
    'reset_secret': '重置 API Secret',
    'root': '根目录',
    'sales_contract': '生成销售合同',
    'scan': '扫描项目文件',
    'secret': '查看 API Secret',
    'services': '维修记录选项',
    'stats': '统计汇总',
    'stock': '库存操作',
    'template': '下载导入模板',
    'toggle_active': '启用或停用',
    'transitions': '状态流转记录',
    'tree': '目录树',
    'unread_count': '未读数量',
    'update_profile': '更新个人资料',
    'upload': '上传文件',
    'upload_attachment': '上传附件',
    'upload_avatar': '上传头像',
    'upload_image': '上传产品图片',
}
FUNCTION_DESCRIPTIONS = {
    'backup_create': '创建数据备份',
    'backup_delete': '删除数据备份',
    'backup_list': '查询数据备份列表',
    'backup_restore': '恢复指定数据备份',
    'backup_restore_latest': '恢复最新数据备份',
    'backup_restore_status': '查询数据恢复进度',
    'database_info': '读取数据库配置信息',
    'database_switch': '切换当前数据库',
    'database_test': '测试数据库连接',
}
VIEW_DESCRIPTIONS = {
    'PowerModelBootstrapView': '读取电源型号配置选项',
    'PowerModelPreviewView': '预览电源型号生成结果',
}


def _doc_first_line(value):
    # 只取类/方法自己的 docstring，避免把 BaseModelViewSet 的说明复制到所有接口。
    doc = (getattr(value, '__dict__', {}) or {}).get('__doc__') or ''
    return doc.strip().splitlines()[0].strip() if doc.strip() else ''


def _view_name(viewset):
    queryset = getattr(viewset, 'queryset', None)
    model = getattr(queryset, 'model', None)
    if model is not None:
        return model._meta.verbose_name
    try:
        name = viewset.get_view_name()
    except Exception:
        name = ''
    return name or viewset.__name__.replace('ViewSet', '')


def _crud_description(view_name, action):
    template = CRUD_DESCRIPTIONS.get(action)
    return template.format(name=view_name) if template else ''


def _action_description(view_name, action_name):
    label = ACTION_DESCRIPTIONS.get(action_name)
    if label:
        return '{}：{}'.format(view_name, label)
    return '{}：{}'.format(view_name, action_name.replace('_', ' '))


def _permissions(viewset, action):
    try:
        codes = _perm_code_for(viewset, action)
    except Exception:
        codes = None
    if not codes:
        return []
    return [codes] if isinstance(codes, str) else list(codes)


def _add(rows, method, path, name, module, permissions, description,
         auth_required=True, source='DRF Router'):
    rows.append({
        'method': method,
        'path': path,
        'name': name,
        'module': module,
        'permissions': permissions or [],
        'description': description or '',
        'auth_required': auth_required,
        'source': source,
    })


def _router_rows(rows):
    from api.core.urls import router

    for prefix, viewset, basename in router.registry:
        base = '/api/{}/'.format(prefix.strip('/'))
        module = viewset.__module__.replace('api.core.views.', '')
        view_name = _view_name(viewset)
        allowed = {
            str(method).upper()
            for method in getattr(viewset, 'http_method_names', METHOD_ORDER)
        }
        disabled = set(getattr(viewset, 'catalog_disabled_actions', ()) or ())
        list_methods = router.get_method_map(viewset, {
            'get': 'list',
            'post': 'create',
        })
        detail_methods = router.get_method_map(viewset, {
            'get': 'retrieve',
            'put': 'update',
            'patch': 'partial_update',
            'delete': 'destroy',
        })
        for method, action in list_methods.items():
            if method.upper() not in allowed or action in disabled:
                continue
            _add(
                rows, method.upper(), base,
                '{}{}'.format(view_name, CRUD_LABELS.get(action, action)),
                module, _permissions(viewset, action),
                _crud_description(view_name, action)
                or _doc_first_line(viewset), source='DRF Router',
            )
        for method, action in detail_methods.items():
            if method.upper() not in allowed or action in disabled:
                continue
            _add(
                rows, method.upper(), base + '{id}/',
                '{}{}'.format(view_name, CRUD_LABELS.get(action, action)),
                module, _permissions(viewset, action),
                _crud_description(view_name, action)
                or _doc_first_line(viewset), source='DRF Router',
            )

        for action_func in viewset.get_extra_actions():
            action_name = action_func.__name__
            if action_name in disabled:
                continue
            url_path = (getattr(action_func, 'url_path', '') or action_name).strip('/')
            path = base + ('{id}/' if getattr(action_func, 'detail', False) else '') + url_path + '/'
            action_doc = _doc_first_line(action_func)
            label = ACTION_DESCRIPTIONS.get(action_name)
            description = (
                action_doc or _action_description(view_name, action_name))
            name = (
                action_doc
                or ('{}{}'.format(view_name, label) if label else '')
                or action_name.replace('_', ' '))
            methods = [
                method.upper() for method, _ in action_func.mapping.items()
                if method.upper() in allowed
            ]
            for method in sorted(
                    methods,
                    key=lambda item: METHOD_ORDER.index(item)
                    if item in METHOD_ORDER else len(METHOD_ORDER)):
                _add(
                    rows, method, path, name, module,
                    _permissions(viewset, action_name), description,
                    source='DRF Action',
                )


def _api_view_rows(rows, pattern, path, view_cls):
    allowed = {
        str(method).upper()
        for method in getattr(view_cls, 'http_method_names', METHOD_ORDER)
    }
    methods = [
        method.upper() for method in ('get', 'post', 'put', 'patch', 'delete')
        if hasattr(view_cls, method) and method.upper() in allowed
    ]
    if not methods:
        methods = ['GET']
    permission_classes = getattr(view_cls, 'permission_classes', None) or []
    public = any(
        isinstance(permission, type) and issubclass(permission, AllowAny)
        for permission in permission_classes
    )
    auth_classes = getattr(view_cls, 'authentication_classes', None)
    if auth_classes is not None and not auth_classes:
        public = True
    permissions = getattr(view_cls, 'permission_codes', None) or []
    if isinstance(permissions, str):
        permissions = [permissions]
    description = (
        _doc_first_line(view_cls)
        or VIEW_DESCRIPTIONS.get(view_cls.__name__, '')
        or (pattern.name or view_cls.__name__).replace('_', ' '))
    name = description or pattern.name or view_cls.__name__
    module = view_cls.__module__.replace('api.core.views.', '')
    if path.startswith('/api/auth/'):
        module = 'auth'
    for method in methods:
        _add(
            rows, method, path, name, module, permissions, description,
            auth_required=not public, source='APIView',
        )


def _explicit_rows(rows):
    from api.core import urls as api_urls

    for pattern in api_urls.urlpatterns:
        if not isinstance(pattern, URLPattern):
            continue
        view_cls = getattr(pattern.callback, 'cls', None)
        if view_cls is None:
            continue
        route = str(pattern.pattern).lstrip('/')
        _api_view_rows(rows, pattern, '/api/' + route, view_cls)


def _root_rows(rows):
    from api.cono_api import urls as root_urls

    for pattern in root_urls.urlpatterns:
        if not isinstance(pattern, URLPattern):
            continue
        view_cls = getattr(pattern.callback, 'cls', None)
        if view_cls is None:
            continue
        path = '/' + str(pattern.pattern).lstrip('/')
        if not path.startswith('/api/'):
            continue
        _api_view_rows(rows, pattern, path, view_cls)


def _function_rows(rows):
    from api.core import urls as api_urls

    for pattern in api_urls.urlpatterns:
        if not isinstance(pattern, URLPattern):
            continue
        callback = pattern.callback
        if getattr(callback, 'cls', None) is not None:
            continue
        name = getattr(callback, '__name__', '')
        methods = FUNCTION_METHODS.get(name)
        if not methods:
            continue
        path = '/api/' + str(pattern.pattern).lstrip('/')
        description = (
            _doc_first_line(callback)
            or FUNCTION_DESCRIPTIONS.get(name, '')
            or name.replace('_', ' '))
        module = callback.__module__.replace('api.core.views.', '')
        for method in methods:
            _add(
                rows, method, path, description or name, module,
                FUNCTION_PERMISSIONS.get(name, []), description,
                auth_required=True, source='Function View',
            )


def build_api_catalog():
    rows = []
    _router_rows(rows)
    _explicit_rows(rows)
    _root_rows(rows)
    _function_rows(rows)
    rows.sort(key=lambda item: (item['path'], METHOD_ORDER.index(item['method'])))
    return rows
