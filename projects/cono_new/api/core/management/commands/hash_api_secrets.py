"""把历史明文 API Secret 迁移为哈希存储。"""
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand

from api.core.models import ApiCredential


class Command(BaseCommand):
    help = '哈希 apicredential 中仍为明文的 Secret，迁移后旧 Secret 仍可继续调用'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='只统计，不写库')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        changed = 0
        rows = ApiCredential.objects.exclude(app_secret='')
        for row in rows.iterator():
            changed += 1
            if not dry_run:
                row.app_secret_hash = make_password(row.app_secret)
                row.app_secret_hint = '{}****{}'.format(
                    row.app_secret[:4], row.app_secret[-4:])
                row.app_secret = ''
                row.save(update_fields=[
                    'app_secret', 'app_secret_hash', 'app_secret_hint'])
        prefix = '[dry-run] ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            '{}已哈希 {} 条 API Secret'.format(prefix, changed)))
