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
                _doc_first_line(viewset), source='DRF Router',
            )
        for method, action in detail_methods.items():
            if method.upper() not in allowed or action in disabled:
                continue
            _add(
                rows, method.upper(), base + '{id}/',
                '{}{}'.format(view_name, CRUD_LABELS.get(action, action)),
                module, _permissions(viewset, action),
                _doc_first_line(viewset), source='DRF Router',
            )

        for action_func in viewset.get_extra_actions():
            action_name = action_func.__name__
            if action_name in disabled:
                continue
            url_path = (getattr(action_func, 'url_path', '') or action_name).strip('/')
            path = base + ('{id}/' if getattr(action_func, 'detail', False) else '') + url_path + '/'
            description = _doc_first_line(action_func) or _doc_first_line(viewset)
            name = description or action_name.replace('_', ' ')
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
    description = _doc_first_line(view_cls)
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
        description = _doc_first_line(callback)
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
