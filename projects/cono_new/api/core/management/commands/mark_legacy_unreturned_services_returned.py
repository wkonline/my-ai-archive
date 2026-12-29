"""把 2025 年前的历史未返件售后工单标记为已返。

默认 dry-run；确认后加 --apply。只改 service.return_status 和备注，
不创建 return_product 假记录。
"""

import datetime
import json

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cono import models


class Command(BaseCommand):
    help = '把指定日期前的未返件售后工单标记为已返（默认 dry-run）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际写库；不加时只打印将要修改的工单')
        parser.add_argument(
            '--before', default=models.RETURN_PRODUCT_START_DATE.isoformat(),
            help='只处理该日期之前的未返件工单，默认 {}'.format(
                models.RETURN_PRODUCT_START_DATE.isoformat()))
        parser.add_argument(
            '--json', action='store_true',
            help='输出待处理工单的 JSON，便于逐条核对')

    def handle(self, *args, **options):
        try:
            before = datetime.date.fromisoformat(options['before'])
        except ValueError:
            raise CommandError('--before 必须是 YYYY-MM-DD 格式')

        queryset = models.Service.objects.filter(
            is_delete=False, warranty_end=2, return_status=1,
            date__lt=before,
        ).select_related('customer').order_by('date', 'id')
        total = queryset.count()
        samples = [{
            'id': service.id,
            'service_number': service.service_number,
            'date': service.date.isoformat() if service.date else '',
            'customer': service.customer.company_name if service.customer else '',
        } for service in queryset[:20]]

        applied = 0
        if options['apply'] and total:
            note = '{} 前未返件历史数据，标记已返'.format(before.isoformat())
            with transaction.atomic():
                for service in queryset.iterator():
                    description = service.description or ''
                    if note not in description:
                        prefix = description[:max(0, 128 - len(note) - 1)]
                        service.description = (
                            prefix + ('；' if prefix else '') + note)[:128]
                    service.return_status = 2
                    service.save(update_fields=[
                        'return_status', 'description', 'update_time'])
                    applied += 1

        if options['json']:
            self.stdout.write(json.dumps({
                'before': before.isoformat(),
                'count': total,
                'applied': applied,
                'samples': samples,
            }, ensure_ascii=False, indent=2))
            return

        self.stdout.write('{} 前未返件工单：{} 条'.format(before.isoformat(), total))
        for sample in samples:
            self.stdout.write('  {service_number}  {date}  {customer}'.format(**sample))
        if total > len(samples):
            self.stdout.write('  ... 其余 {} 条'.format(total - len(samples)))
        if options['apply']:
            self.stdout.write(self.style.SUCCESS('已标记为已返：{} 条'.format(applied)))
        elif total:
            self.stdout.write('未写库；确认后加 --apply 执行')
