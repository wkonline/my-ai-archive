"""把合同主目录序号里的年份前缀去掉。

例如 2026年度/2026151----合同号----客户 改为
     2026年度/151----合同号----客户

默认只预演，确认后加 --apply。只改目录名，不合并目录。
"""
import os
import re

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from api.core import models
from api.core.project_files import (
    apply_shared_permissions, contract_base, contract_sequence, safe_join)

ROOT_DIR_RE = re.compile(r'^(?P<seq>\d+)----(?P<rest>.+)$')


class Command(BaseCommand):
    help = '去掉合同主目录名称序号中的年份前缀（默认只预演）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际重命名目录并更新索引；不加时只预演。')
        parser.add_argument(
            '--contract', help='只处理指定合同 ID 或合同号。')
        parser.add_argument(
            '--limit', type=int, default=50,
            help='预览时最多打印多少条，默认 50。')

    def _contracts(self, options):
        qs = models.Contract.objects.filter(
            is_delete=False).select_related('customer').order_by('date', 'id')
        value = (options.get('contract') or '').strip()
        if value:
            lookup = Q(contract_number=value)
            if value.isdigit():
                lookup |= Q(pk=int(value))
            qs = qs.filter(lookup)
        return qs

    def _target(self, contract):
        old = contract_base(contract)
        parent, name = (old.rsplit('/', 1) if '/' in old else ('', old))
        match = ROOT_DIR_RE.match(name)
        if not match:
            return old, '', ''
        new_name = '{:03d}----{}'.format(
            contract_sequence(contract), match.group('rest'))
        new = '{}/{}'.format(parent, new_name) if parent else new_name
        return old, new, new_name

    def _update_index(self, contract, old, new, new_name):
        for folder in models.ProjectFolder.objects.filter(
                relative_path=old):
            folder.relative_path = new
            folder.name = new_name
            folder.parent_path = os.path.dirname(new)
            folder.save(update_fields=['relative_path', 'name', 'parent_path'])
        for folder in models.ProjectFolder.objects.filter(
                relative_path__startswith=old + '/'):
            folder.relative_path = new + folder.relative_path[len(old):]
            folder.parent_path = os.path.dirname(folder.relative_path)
            folder.save(update_fields=['relative_path', 'parent_path'])
        for doc in models.ProjectDocument.objects.filter(
                relative_path__startswith=old + '/'):
            doc.relative_path = new + doc.relative_path[len(old):]
            doc.save(update_fields=['relative_path'])

    def handle(self, *args, **options):
        apply_changes = options['apply']
        limit = options['limit']
        plans = []
        skipped = 0
        errors = []

        for contract in self._contracts(options):
            old, new, new_name = self._target(contract)
            if not new or old == new:
                skipped += 1
                continue
            try:
                old_abs = safe_join(old)
                new_abs = safe_join(new)
            except ValueError as exc:
                errors.append('{}：{}'.format(contract.contract_number, exc))
                continue
            if not os.path.isdir(old_abs):
                skipped += 1
                continue
            if os.path.exists(new_abs):
                errors.append('{}：目标目录已存在 {}'.format(
                    contract.contract_number, new))
                continue
            if models.ProjectFolder.objects.filter(
                    relative_path=new).exists():
                errors.append('{}：索引中已存在目标目录 {}'.format(
                    contract.contract_number, new))
                continue
            plans.append((contract, old, new, new_name, old_abs, new_abs))

        self.stdout.write('找到 {} 个需要修改的合同目录。'.format(len(plans)))
        for contract, old, new, _new_name, _old_abs, _new_abs in plans[:limit]:
            self.stdout.write('  {}: {} -> {}'.format(
                contract.contract_number, old, new))
        if len(plans) > limit:
            self.stdout.write('  ... 另有 {} 条未显示（--limit 可调整）'.format(
                len(plans) - limit))
        if errors:
            self.stdout.write(self.style.ERROR(
                '有 {} 个目录无法处理：'.format(len(errors))))
            for error in errors[:limit]:
                self.stdout.write('  ' + error)
        if skipped:
            self.stdout.write('跳过 {} 个无目录或无需修改的合同。'.format(skipped))

        if not apply_changes:
            self.stdout.write('')
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，未修改目录。确认后加 --apply 执行。'))
            return
        if errors:
            self.stdout.write(self.style.ERROR(
                '存在无法处理的目录，已停止，未执行重命名。'))
            return

        renamed = 0
        apply_errors = []
        for contract, old, new, new_name, old_abs, new_abs in plans:
            try:
                with transaction.atomic():
                    os.makedirs(os.path.dirname(new_abs), exist_ok=True)
                    os.rename(old_abs, new_abs)
                    try:
                        self._update_index(contract, old, new, new_name)
                    except Exception:
                        # 数据库更新失败时把目录改回去，避免文件系统和索引不一致。
                        os.rename(new_abs, old_abs)
                        raise
                apply_shared_permissions(new_abs, is_dir=True)
                renamed += 1
            except Exception as exc:
                apply_errors.append('{}：{}'.format(
                    contract.contract_number, exc))

        self.stdout.write('')
        if apply_errors:
            self.stdout.write(self.style.ERROR(
                '有 {} 个目录重命名失败：'.format(len(apply_errors))))
            for error in apply_errors[:limit]:
                self.stdout.write('  ' + error)
        self.stdout.write(self.style.SUCCESS(
            '已重命名 {} 个合同目录。'.format(renamed)))
