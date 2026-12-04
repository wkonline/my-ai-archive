"""一次性修正 2024 年之前的合同 order_number 历史数据。

背景：migration 0001 把 order_number default=1，而早期老系统从未在创建时
分配递增编号，导致所有 2024 年前的合同 order_number 全部是 1（另有 1 条是 0）。
新系统在 2024 年起统一用 '{年}001', '{年}002' … 的整数编号（如 2024001），
这里按合同 date 为基准，对历史数据重新编号。

用法：
    python manage.py fix_order_numbers            # 只预览，不写库
    python manage.py fix_order_numbers --apply    # 实际执行更新
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from api.core import models


class Command(BaseCommand):
    help = '修正 2024 年前合同的 order_number（默认 dry-run，加 --apply 写库）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际写库；不加此参数时只打印预览。')
        parser.add_argument(
            '--limit', type=int, default=30,
            help='预览模式最多打印多少条明细，默认 30。')

    def handle(self, *args, **options):
        apply_changes = options['apply']
        limit = options['limit']

        qs = models.Contract.objects.filter(
            date__year__lt=2024, is_delete=False
        ).select_related('customer').order_by('date')
        total = qs.count()
        self.stdout.write('命中待处理合同: {} 条'.format(total))

        if total == 0:
            self.stdout.write(self.style.SUCCESS('无需修正。'))
            return

        from collections import defaultdict
        groups = defaultdict(list)
        for c in qs:
            groups[c.date.year].append(c)

        changes = []
        for year in sorted(groups.keys()):
            members = groups[year]
            for idx, c in enumerate(members, start=1):
                new_val = int('{}{:03d}'.format(year, idx))
                changes.append({
                    'id': c.id,
                    'date': str(c.date),
                    'contract_no': c.contract_number,
                    'old': c.order_number,
                    'new': new_val,
                })

        self.stdout.write('按年份分布:')
        for year in sorted(groups.keys()):
            cnt = len(groups[year])
            self.stdout.write(
                '  {}: {} 条 → 从 {}001 到 {}{:03d}'.format(
                    year, cnt, year, year, cnt))

        existing_numbers = set(
            models.Contract.objects.exclude(
                id__in=[c['id'] for c in changes]
            ).values_list('order_number', flat=True))
        conflicts = [c for c in changes if c['new'] in existing_numbers]
        if conflicts:
            self.stdout.write(self.style.ERROR(
                '存在 {} 条会与已有编号冲突！例如：'
                'id={} 将设为 {}，但已存在该号。'.format(
                    len(conflicts),
                    conflicts[0]['id'], conflicts[0]['new'])))
            return

        self.stdout.write('')
        self.stdout.write(
            '前 {} 条预览（按 date 升序）：'.format(min(limit, len(changes))))
        for c in changes[:limit]:
            self.stdout.write(
                '  id={:>5}  date={}  '
                'order_number: {:>5} -> {:>7}  '
                '(合同号={})'.format(
                    c['id'], c['date'],
                    c['old'], c['new'], c['contract_no']))
        if len(changes) > limit:
            self.stdout.write(
                '  ... 另有 {} 条未显示（--limit 可调整）'.format(
                    len(changes) - limit))

        if not apply_changes:
            self.stdout.write('')
            self.stdout.write(self.style.WARNING(
                '当前为预览模式，未修改任何数据。'
                '确认无误后加 --apply 执行。'))
            return

        with transaction.atomic():
            for c in changes:
                models.Contract.objects.filter(id=c['id']).update(
                    order_number=c['new'])

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            '已修正 {} 条历史合同的 order_number。'.format(len(changes))))
