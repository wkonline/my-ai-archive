"""把账号密码表里的历史明文密码迁移为加密格式。"""
from django.core.management.base import BaseCommand

from cono import models
from cono.tools.secret_box import decrypt_secret, encrypt_secret, is_encrypted


class Command(BaseCommand):
    help = '加密 account_vault 中仍为明文的密码'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='只统计，不写库')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        rows = models.AccountVault.objects.exclude(password__isnull=True).exclude(password='')
        changed = 0
        invalid = 0
        for row in rows.iterator():
            if is_encrypted(row.password):
                if not decrypt_secret(row.password):
                    invalid += 1
                    self.stderr.write(
                        '解密失败 id={} name={}，可能是旧密钥或密文被截断'.format(
                            row.id, row.name))
                continue
            encrypted = encrypt_secret(row.password)
            if decrypt_secret(encrypted) != str(row.password):
                self.stderr.write(
                    '加密校验失败 id={} name={}，已跳过'.format(row.id, row.name))
                invalid += 1
                continue
            changed += 1
            if not dry_run:
                row.password = encrypted
                row.save(update_fields=['password'])
        prefix = '[dry-run] ' if dry_run else ''
        self.stdout.write(self.style.SUCCESS(
            '{}已加密 {} 条账号密码'.format(prefix, changed)))
        if invalid:
            self.stdout.write(self.style.WARNING(
                '{} 条密文无法解密或校验失败，请检查 CONO_SECRET_KEY 是否一致'.format(
                    invalid)))
