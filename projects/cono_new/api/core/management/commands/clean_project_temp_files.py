"""清理项目跟踪表里的 Office / 同步临时文件。

Office 打开文档会生成 ``~$xxx.docx``，Synology Drive 等工具可能生成 ``~~xxx``。
这些文件不属于项目资料，默认只列出；加 ``--apply`` 才删除文件并清理索引。
"""
import os

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from api.core import models
from api.core.project_files import root

TEMP_PREFIXES = ('~~', '~$')


def _is_temp(filename):
    return (filename or '').startswith(TEMP_PREFIXES)


class Command(BaseCommand):
    help = '删除项目跟踪表下 ~~ / ~$ 临时文件，并清理对应索引（默认 dry-run）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际删除文件与索引；不加时只列出')
        parser.add_argument(
            '--root', default='',
            help='临时覆盖项目跟踪表根目录，默认读取 PROJECT_FILES_ROOT')

    def handle(self, *args, **options):
        base = options['root'] or root()
        if not base or not os.path.isdir(base):
            raise CommandError('项目跟踪表目录不存在：{}'.format(base or '未配置'))

        files = []
        for dirpath, _dirnames, filenames in os.walk(base):
            for filename in filenames:
                if not _is_temp(filename):
                    continue
                path = os.path.join(dirpath, filename)
                if os.path.isfile(path):
                    files.append(path)

        documents = list(models.ProjectDocument.objects.filter(
            Q(filename__startswith='~~') | Q(filename__startswith='~$')
        ).values_list('id', 'relative_path', 'filename'))

        self.stdout.write('临时文件 {} 个，索引记录 {} 条。'.format(
            len(files), len(documents)))
        for path in files[:50]:
            self.stdout.write('  {}'.format(
                os.path.relpath(path, base).replace(os.sep, '/')))
        if len(files) > 50:
            self.stdout.write('  ...')
        for _id, relative_path, _filename in documents[:50]:
            self.stdout.write('  [索引] {}'.format(relative_path))
        if len(documents) > 50:
            self.stdout.write('  [索引] ...')

        if not options['apply']:
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，未删除。确认后加 --apply 执行。'))
            return

        deleted = 0
        failed = {}
        for path in files:
            try:
                os.remove(path)
                deleted += 1
            except OSError as exc:
                relative_path = os.path.relpath(path, base).replace(os.sep, '/')
                failed[relative_path] = str(exc)

        # 删除已不存在文件的索引；删除失败的文件保留索引，避免页面显示“文件已消失”。
        document_ids = [
            document_id for document_id, relative_path, _filename in documents
            if relative_path not in failed
        ]
        deleted_documents = 0
        if document_ids:
            deleted_documents, _ = models.ProjectDocument.objects.filter(
                id__in=document_ids).delete()

        self.stdout.write(self.style.SUCCESS(
            '已删除文件 {} 个，索引记录 {} 条。'.format(
                deleted, deleted_documents)))
        if failed:
            for relative_path, error in failed.items():
                self.stderr.write('删除失败：{}（{}）'.format(relative_path, error))
            raise CommandError('有 {} 个文件删除失败，索引已保留'.format(len(failed)))
