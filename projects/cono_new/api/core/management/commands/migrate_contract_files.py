import os
import shutil

from django.core.management.base import BaseCommand

from api.core import models, project_files

MAPPING = {
    'electrical_drawings': '电气图纸及装箱打印资料',
    'mechanical_drawings': '机构图纸',
    'instruction': '生产任务单技术说明',
    'packing_list': '装箱资料',
    'other_file': '其他资料',
}


class Command(BaseCommand):
    help = '把旧 ContractFile 的 5 类文件迁移到项目跟踪表共享目录'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')

    def handle(self, *args, **options):
        dry = options['dry_run']
        moved = 0
        for obj in models.ContractFile.objects.filter(is_delete=False):
            plan = obj.contract
            contract = plan.contract if plan else None
            if contract is None:
                continue
            project_files.ensure_contract_folder(contract)
            base = project_files.contract_folder(contract)
            for field, category in MAPPING.items():
                ff = getattr(obj, field)
                if not ff:
                    continue
                src = ff.path
                if not os.path.isfile(src):
                    continue
                rel_dir = '{}/{}'.format(base, category)
                if category == '其他资料':
                    project_files.create_folder(contract, base, category)
                target = os.path.join(
                    project_files.safe_join(rel_dir), os.path.basename(src))
                if dry:
                    self.stdout.write('{} -> {}'.format(src, target))
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.move(src, target)
                rel_file = '{}/{}'.format(rel_dir, os.path.basename(target))
                folder = models.ProjectFolder.objects.filter(
                    relative_path=rel_dir).first()
                models.ProjectDocument.objects.update_or_create(
                    relative_path=rel_file,
                    defaults={
                        'contract': contract,
                        'folder': folder,
                        'filename': os.path.basename(target),
                        'size': os.path.getsize(target),
                        'mtime': project_files._mtime(target),
                        'sha256': project_files._file_sha256(target),
                        'source': 'scan',
                        'missing': False,
                        'is_delete': False,
                    })
                moved += 1
        self.stdout.write('done: {}'.format(moved))
