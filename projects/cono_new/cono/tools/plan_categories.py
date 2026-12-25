"""生产计划只允许感应加热电源、感应斩波电源两类产品。"""
from django.db.models import Q

PRODUCTION_PLAN_CATEGORY_NAMES = ('感应加热电源', '感应斩波电源')
# 老数据里有些分类名称被改过，但分类 ID 仍是 10/20。
PRODUCTION_PLAN_CATEGORY_IDS = (10, 20)


def is_production_plan_category(category):
    if category is None:
        return False
    if getattr(category, 'id', None) in PRODUCTION_PLAN_CATEGORY_IDS:
        return True
    name = getattr(category, 'name', '') or ''
    return any(term in name for term in PRODUCTION_PLAN_CATEGORY_NAMES)


def production_plan_category_q(field='category'):
    prefix = '{}__'.format(field) if field else ''
    query = Q(**{'{}id__in'.format(prefix): PRODUCTION_PLAN_CATEGORY_IDS})
    for term in PRODUCTION_PLAN_CATEGORY_NAMES:
        query |= Q(**{'{}name__icontains'.format(prefix): term})
    return query


def production_power_record_category_q(
        plan_path='contract', snapshot_field='productcategory'):
    """匹配任务单/发货单：计划分类或单据上的产品名称快照属于两类电源。"""
    query = production_plan_category_q('{}__productcategory'.format(plan_path))
    for term in PRODUCTION_PLAN_CATEGORY_NAMES:
        query |= Q(**{'{}__icontains'.format(snapshot_field): term})
        query |= Q(**{
            '{}__product__productcategory__name__icontains'.format(plan_path): term,
        })
    return query
