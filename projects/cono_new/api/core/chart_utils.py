"""图表聚合工具：按月份一次 GROUP BY，避免统计接口循环查询。"""
import datetime

from django.db.models import Count, Sum
from django.db.models.functions import ExtractMonth


def monthly_counts(queryset, date_field, year):
    """返回指定年份 1-12 月的记录数。"""
    start = datetime.date(year, 1, 1)
    end = datetime.date(year + 1, 1, 1)
    rows = (
        queryset.filter(**{f'{date_field}__gte': start, f'{date_field}__lt': end})
        .annotate(month_bucket=ExtractMonth(date_field))
        .values('month_bucket')
        .annotate(total=Count('id'))
        .order_by('month_bucket')
    )
    totals = {row['month_bucket']: row['total'] for row in rows}
    return [totals.get(month, 0) for month in range(1, 13)]


def monthly_sums(queryset, date_field, amount_field, year):
    """返回指定年份 1-12 月的金额/数量汇总。"""
    start = datetime.date(year, 1, 1)
    end = datetime.date(year + 1, 1, 1)
    rows = (
        queryset.filter(**{f'{date_field}__gte': start, f'{date_field}__lt': end})
        .annotate(month_bucket=ExtractMonth(date_field))
        .values('month_bucket')
        .annotate(total=Sum(amount_field))
        .order_by('month_bucket')
    )
    totals = {row['month_bucket']: row['total'] for row in rows}
    return [totals.get(month, 0) or 0 for month in range(1, 13)]
