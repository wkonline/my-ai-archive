"""物理清理项目资料索引中的软删除行。

项目资料索引改为物理删除后，历史 `is_delete=True` 行仍会占用
`project_folder` / `project_document` 空间。本命令默认只统计，加 --apply 才删。
"""
import json

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from api.core import models


class Command(BaseCommand):
    help = '物理删除 project_folder / project_document 的软删除行（默认 dry-run）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际删除；不加时只打印待删除数量')
        parser.add_argument(
            '--json', action='store_true',
            help='输出待删除记录的 ID 和路径')

    def handle(self, *args, **options):
        folders = models.ProjectFolder.objects.filter(is_delete=True)
        documents = models.ProjectDocument.objects.filter(
            Q(is_delete=True) | Q(folder__is_delete=True))

        folder_rows = list(folders.order_by('id').values_list('id', 'relative_path'))
        document_rows = list(
            documents.order_by('id').values_list('id', 'relative_path'))

        if options['json']:
            self.stdout.write(json.dumps({
                'folders': folder_rows,
                'documents': document_rows,
            }, ensure_ascii=False))

        self.stdout.write('待删除目录索引 {} 条，文件索引 {} 条。'.format(
            len(folder_rows), len(document_rows)))
        if not options['apply']:
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，未删除数据。确认后加 --apply 执行。'))
            return

        with transaction.atomic():
            documents.delete()
            folders.delete()
        self.stdout.write(self.style.SUCCESS(
            '已删除目录索引 {} 条，文件索引 {} 条。'.format(
                len(folder_rows), len(document_rows))))
