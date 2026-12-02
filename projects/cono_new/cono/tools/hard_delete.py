"""物理删除工具。

仓库里大部分模型继承 ModelBase（带 is_delete），删除时置位即可。但
department / user / warehouse / productcategory / product 这 5 个模型直接继承
models.Model，表里根本没有 is_delete 列，历史上它们的删除视图却照抄了
`update(is_delete=True)`，请求必然 500，删除功能一直是坏的。

这 5 个模型全部被 PROTECT 外键引用（仓库→产品、部门→员工、分类→产品…），
被引用时数据库会拒绝删除。所以统一走物理删除 + 把 PROTECT 转成可读提示，
与新 API 的 BaseModelViewSet.perform_destroy（无 is_delete 字段即硬删除）
保持同一套语义。
"""
from django.db.models import ProtectedError
from django.http import JsonResponse

# 这些模型的 _meta.verbose_name 都是默认的英文小写名（'product'、'user'），
# 直接展示给用户看不懂，这里按模型名覆盖成中文。
_MODEL_LABELS = {
    'Announcement': '公告',
    'AnnouncementRead': '公告已读记录',
    'AuthUserProfile': '用户权限配置',
    'Collection': '回款记录',
    'Contract': '合同',
    'Contract_Product': '合同产品明细',
    'Customer': '客户',
    'Department': '部门',
    'FlowStatusLog': '流转状态日志',
    'Invoice': '发票',
    'Plan': '生产计划',
    'PlanQuantityLog': '计划数量变更记录',
    'Product': '产品',
    'ProductArchive': '产品档案',
    'ProductCategory': '产品分类',
    'ProductDelivery': '发货记录',
    'ProductLabel': '产品标签',
    'ProductionTask': '生产任务',
    'ReserveBatch': '预留批次',
    'ReturnProduct': '返修产品',
    'SerialTransition': '序列号流转记录',
    'Service': '售后工单',
    'ServiceDetail': '售后明细',
    'User': '员工',
    'UserLog': '操作日志',
    'Warehouse': '仓库',
}


def _label_of(model):
    return _MODEL_LABELS.get(model.__name__) or str(model._meta.verbose_name)


def delete_or_error(model, nid, label):
    """按主键物理删除一条记录，返回给前端的 JsonResponse。

    被 PROTECT 外键引用时返回 status=False 和可读原因，而不是 500：
    老系统前端只判断 data.status，再把 data.error 展示给用户。
    """
    if not nid:
        return JsonResponse({'status': False, 'error': '缺少要删除的{}'.format(label)})
    try:
        deleted, _ = model.objects.filter(id=nid).delete()
    except ProtectedError as exc:
        names = sorted({_label_of(obj.__class__) for obj in exc.protected_objects})
        return JsonResponse({
            'status': False,
            'error': '该{}已被{}引用，无法删除。'.format(label, '、'.join(names)),
        })
    if not deleted:
        return JsonResponse({'status': False, 'error': '{}不存在或已被删除'.format(label)})
    return JsonResponse({'status': True})
