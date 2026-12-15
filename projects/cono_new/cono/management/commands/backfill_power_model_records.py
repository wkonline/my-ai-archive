"""把生产计划中的产品型号反解后写入电源型号历史。

命令可重复执行：已存在的型号会跳过，无法按当前规则解析的型号会列出来。
"""
from django.core.management.base import BaseCommand

from cono import models
from cono.tools.power_model import backfill_records_from_plans


class Command(BaseCommand):
    help = '匹配生产计划中的产品型号，生成电源型号历史记录'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='只统计，不写入数据库')
        parser.add_argument('--user', help='指定记录创建人用户名；默认取计划制单人')

    def handle(self, *args, **options):
        user = None
        if options.get('user'):
            user = models.User.objects.filter(username=options['user']).first()
            if user is None:
                self.stderr.write(self.style.ERROR(
                    '用户不存在：{}'.format(options['user'])))
                return

        result = backfill_records_from_plans(
            user=user, dry_run=options['dry_run'])
        self.stdout.write(self.style.SUCCESS(
            '生产计划型号匹配{}：共 {} 个型号，新增 {}，已存在 {}，未匹配 {}'.format(
                '预演' if options['dry_run'] else '完成',
                result['total'], result['created'], result['existing'],
                result['unmatched_count'])))
        for model_code in result['unmatched']:
            self.stdout.write('  未匹配：{}'.format(model_code))
