"""按年/月聚合图表数据，避免为每个月单独发一条 SQL。"""
from django.db.models import Count, Sum


def _aggregate(sum_field):
    return Sum(sum_field) if sum_field else Count('id')


def monthly_series(queryset, date_field, year, sum_field=None):
    """返回 1-12 月的合计；sum_field 为空时返回条数。"""
    aggregate = _aggregate(sum_field)
    rows = (
        queryset.order_by()
        .filter(**{f'{date_field}__year': year})
        .values(f'{date_field}__month')
        .annotate(value=aggregate)
    )
    values = {row[f'{date_field}__month']: row['value'] or 0 for row in rows}
    return [values.get(month, 0) for month in range(1, 13)]


def monthly_series_by_year(queryset, date_field, years, sum_field=None):
    """返回 [{year, values[12]}, ...]；sum_field 为空时返回条数。"""
    aggregate = _aggregate(sum_field)
    rows = (
        queryset.order_by()
        .filter(**{f'{date_field}__year__in': years})
        .values(f'{date_field}__year', f'{date_field}__month')
        .annotate(value=aggregate)
    )
    values = {
        (row[f'{date_field}__year'], row[f'{date_field}__month']): row['value'] or 0
        for row in rows
    }
    return [
        {'year': year, 'values': [values.get((year, month), 0) for month in range(1, 13)]}
        for year in years
    ]
