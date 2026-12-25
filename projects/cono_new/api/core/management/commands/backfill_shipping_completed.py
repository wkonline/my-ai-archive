"""把历史合同标记为发货完结。

只写 Contract.shipping_completed，不补生产计划，也不补 ProductDelivery 记录。
默认预演；确认后加 --apply。必须用 --exclude 指定仍需发货的合同号，避免误标全部合同。

    python manage.py backfill_shipping_completed \\
        --exclude CN2026W0824 CN2026B0928 ...

    python manage.py backfill_shipping_completed --apply --exclude ...
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.core import models


class Command(BaseCommand):
    help = '把除排除合同外的历史合同标记为发货完结（不补计划、不补发货记录）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--exclude', nargs='+', required=True, metavar='CONTRACT_NUMBER',
            help='仍需发货、不能标记为完结的合同号；可一次传多个。')
        parser.add_argument(
            '--apply', action='store_true',
            help='实际写库。不加此参数时只预演，不修改数据。')
        parser.add_argument(
            '--limit', type=int, default=50,
            help='预演时最多打印多少张合同，0 表示全部打印，默认 50。')

    def handle(self, *args, **options):
        excluded = {
            value.strip() for value in options['exclude'] if value.strip()
        }
        if not excluded:
            raise CommandError('必须用 --exclude 指定仍需发货的合同号')

        found = set(models.Contract.objects.filter(
            contract_number__in=excluded,
        ).values_list('contract_number', flat=True))
        missing = sorted(excluded - found)
        if missing:
            self.stdout.write(self.style.WARNING(
                '未找到以下排除合同号：{}'.format('、'.join(missing))))

        queryset = models.Contract.objects.filter(
            is_delete=False,
        ).exclude(
            contract_number__in=excluded,
        ).order_by('contract_number')

        targets = list(queryset.filter(
            shipping_completed=False,
        ).values_list('id', 'contract_number', 'customer__company_name'))
        already_completed = queryset.filter(shipping_completed=True).count()

        self.stdout.write(
            '合同总数 {} 张，排除 {} 个合同号；已标记 {} 张，'
            '本次待标记 {} 张。'.format(
                queryset.count(), len(excluded), already_completed,
                len(targets)))
        if not options['apply']:
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，不写入数据库；确认后加 --apply 执行。'))

        limit = options['limit']
        shown = targets if limit <= 0 else targets[:limit]
        for _, number, customer_name in shown:
            self.stdout.write('  {} / {}'.format(number, customer_name or ''))
        if limit > 0 and len(targets) > limit:
            self.stdout.write('  ... 另有 {} 张合同未显示'.format(
                len(targets) - limit))

        if not options['apply'] or not targets:
            return

        with transaction.atomic():
            updated = models.Contract.objects.filter(
                id__in=[row[0] for row in targets],
                shipping_completed=False,
            ).update(shipping_completed=True)

        self.stdout.write(self.style.SUCCESS(
            '已将 {} 张合同标记为发货完结。'.format(updated)))
