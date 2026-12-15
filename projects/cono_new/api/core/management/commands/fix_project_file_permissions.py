import os

from django.core.management.base import BaseCommand

from api.core.project_files import apply_shared_permissions, root


class Command(BaseCommand):
    help = '修复项目跟踪表已有文件/目录权限，让 Synology Drive 账户可读写'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        base = root()
        if not base or not os.path.isdir(base):
            self.stderr.write('项目资料目录不存在：{}'.format(base))
            return

        count = 0
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [
                name for name in dirnames
                if not os.path.islink(os.path.join(dirpath, name))
            ]
            for name in dirnames + filenames:
                path = os.path.join(dirpath, name)
                if os.path.islink(path):
                    continue
                if options['dry_run']:
                    self.stdout.write(path)
                else:
                    apply_shared_permissions(path, is_dir=os.path.isdir(path))
                count += 1
        self.stdout.write('done: {}'.format(count))
