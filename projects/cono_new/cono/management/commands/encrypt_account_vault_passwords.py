"""把账号密码表里的历史明文密码迁移为加密格式。"""
from django.core.management.base import BaseCommand

from cono import models
from cono.tools.secret_box import encrypt_secret, is_encrypted


class Command(BaseCommand):
    help = '加密 account_vault 中仍为明文的密码'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='只统计，不写库')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        rows = models.AccountVault.objects.exclude(password__isnull=True).exclude(password='')
        changed = 0
        for row in rows.iterator():
            if is_encrypted(row.password):
                continue
            changed += 1
            if not dry_run:
                row.password = encrypt_secret(row.password)
                row.save(update_fields=['password'])
        prefix = '[dry-run] ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            '{}已加密 {} 条账号密码'.format(prefix, changed)))
