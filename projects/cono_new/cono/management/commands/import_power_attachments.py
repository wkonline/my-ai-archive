"""从《电源各行业附件编码.xls》导入行业附件。

默认读取“打印版行业编码”工作表。附件编码统一转成两位字符串，
Excel 里的数字 1 会变成 01。
"""
import re

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cono import models
from cono.tools.power_model import create_version


HEADER_CODE_RE = re.compile(r'[（(]([A-Za-z])[）)]\s*$')
DEFAULT_SHEET = '打印版行业编码'


def _header_code(header):
    match = HEADER_CODE_RE.search(str(header).strip())
    if not match:
        return None
    return match.group(1).upper()


def _header_name(header):
    text = str(header).strip()
    match = HEADER_CODE_RE.search(text)
    if match:
        text = text[:match.start()]
    return text.strip()


def _normalize_code(value):
    text = str(value).strip()
    if text.endswith('.0'):
        text = text[:-2]
    if not text.isdigit():
        raise ValueError('附件编码不是数字: {}'.format(value))
    text = text.zfill(2)
    if len(text) != 2:
        raise ValueError('附件编码必须是两位: {}'.format(value))
    return text


class Command(BaseCommand):
    help = '从电源各行业附件编码 Excel 导入行业和附件'

    def add_arguments(self, parser):
        parser.add_argument('path', help='Excel 文件路径')
        parser.add_argument('--sheet', default=DEFAULT_SHEET, help='工作表名称')
        parser.add_argument('--dry-run', action='store_true', help='只统计，不写入数据库')

    def handle(self, *args, **options):
        path = options['path']
        sheet = options['sheet']
        dry_run = options['dry_run']
        try:
            frame = pd.read_excel(path, sheet_name=sheet, header=0, dtype=str)
        except Exception as exc:
            raise CommandError('读取 Excel 失败: {}'.format(exc))

        if frame.shape[1] < 2:
            raise CommandError('Excel 至少需要一列行业和一列附件')

        code_column = frame.columns[0]
        stats = {'industries': 0, 'created': 0, 'updated': 0, 'unchanged': 0, 'skipped': 0}
        errors = []
        changed = False

        with transaction.atomic():
            for column_index, column in enumerate(frame.columns[1:], start=1):
                industry_code = _header_code(column)
                if not industry_code:
                    errors.append('无法识别行业表头: {}'.format(column))
                    continue
                industry_name = _header_name(column)
                industry, created = models.PowerIndustry.objects.get_or_create(
                    code=industry_code,
                    defaults={'name': industry_name, 'sort': column_index})
                if created:
                    stats['industries'] += 1
                    changed = True
                elif industry_name and industry.name != industry_name:
                    industry.name = industry_name
                    industry.save(update_fields=['name', 'update_time'])
                    changed = True

                for index, raw_code in frame[code_column].items():
                    raw_name = frame.at[index, column]
                    if pd.isna(raw_code) or not str(raw_code).strip():
                        continue
                    if pd.isna(raw_name) or not str(raw_name).strip():
                        stats['skipped'] += 1
                        continue
                    try:
                        code = _normalize_code(raw_code)
                    except ValueError as exc:
                        errors.append('{} 第 {} 行: {}'.format(column, index + 2, exc))
                        continue
                    name = str(raw_name).strip()
                    sort = int(index) + 1
                    attachment = models.PowerIndustryAttachment.objects.filter(
                        industry=industry, code=code).first()
                    if attachment is None:
                        models.PowerIndustryAttachment.objects.create(
                            industry=industry, code=code, name=name, sort=sort, is_active=True)
                        stats['created'] += 1
                        changed = True
                    elif (attachment.name, attachment.sort, attachment.is_active) != (name, sort, True):
                        attachment.name = name
                        attachment.sort = sort
                        attachment.is_active = True
                        attachment.save(update_fields=['name', 'sort', 'is_active', 'update_time'])
                        stats['updated'] += 1
                        changed = True
                    else:
                        stats['unchanged'] += 1

            if errors:
                raise CommandError('导入校验失败:\n{}'.format('\n'.join(errors)))

            if changed or not models.PowerModelRuleVersion.objects.filter(
                    is_current=True).exists():
                create_version(change_note='导入行业附件')

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            '行业附件导入{}：{}'.format(
                '预演' if dry_run else '完成',
                '，'.join('{}={}'.format(k, v) for k, v in stats.items()))))
