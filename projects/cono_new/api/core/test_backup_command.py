import io
import os
import tempfile
from datetime import date, datetime
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from cono.tools import db_backup

DB_CONFIG = {'name': 'cono', 'user': 'cono', 'password': 'x',
             'host': '127.0.0.1', 'port': '3306'}


class AutoBackupNamingTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings_override = override_settings(BACKUP_DIR=self.tmp.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

    def _touch(self, name):
        path = os.path.join(self.tmp.name, name)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('-- dump')
        return path

    @patch('cono.tools.db_backup.db_config', return_value=DB_CONFIG)
    def test_auto_files_ignore_manual_backup(self, _config):
        auto_one = self._touch('cono_auto202612102300.sql')
        auto_two = self._touch('conoauto202612102301.sql')
        self._touch('cono_202612102300.sql')

        self.assertEqual(db_backup.auto_backup_files(), [auto_one, auto_two])
        self.assertTrue(db_backup.auto_backup_exists(date(2026, 12, 10)))
        self.assertFalse(db_backup.auto_backup_exists(date(2026, 12, 11)))

    @patch('cono.tools.db_backup.db_config', return_value=DB_CONFIG)
    def test_latest_auto_backup_ignores_manual_backup(self, _config):
        auto = self._touch('cono_auto202612102300.sql')
        self._touch('cono_202612110900.sql')
        self.assertEqual(db_backup.latest_auto_backup(), auto)


class BackupDatabaseCommandTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings_override = override_settings(BACKUP_DIR=self.tmp.name, DB_BACKUP_HOUR=1)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.now = timezone.make_aware(datetime(2026, 12, 10, 1, 0))

    def _touch(self, name):
        path = os.path.join(self.tmp.name, name)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('-- dump')
        return path

    @patch('cono.tools.db_backup.db_config', return_value=DB_CONFIG)
    @patch('cono.tools.db_backup.timezone.localtime')
    @patch('cono.tools.db_backup.create_backup')
    def test_due_skips_when_today_auto_backup_exists(self, create, localtime, _config):
        localtime.return_value = self.now
        self._touch('cono_auto202612102300.sql')
        out = io.StringIO()

        call_command('backup_database', if_due=True, verbose=True, stdout=out)

        create.assert_not_called()
        self.assertIn('今天已有自动备份', out.getvalue())

    @patch('cono.tools.db_backup.db_config', return_value=DB_CONFIG)
    @patch('cono.tools.db_backup.timezone.localtime')
    @patch('cono.tools.db_backup.create_backup')
    def test_manual_backup_does_not_block_auto_backup(self, create, localtime, _config):
        localtime.return_value = self.now
        self._touch('cono_202612100900.sql')
        create.side_effect = lambda prefix: self._touch('cono_auto202612102300.sql')

        call_command('backup_database', if_due=True)

        create.assert_called_once_with(prefix=db_backup.AUTO_PREFIX)

    @override_settings(DB_BACKUP_HOUR=1)
    def test_auto_backup_hour_reads_setting(self):
        self.assertEqual(db_backup.auto_backup_hour(), 1)

    @patch('cono.tools.db_backup.db_config', return_value=DB_CONFIG)
    @patch('cono.tools.db_backup.timezone.localtime')
    @patch('cono.tools.db_backup.create_backup')
    def test_before_backup_hour_skips(self, create, localtime, _config):
        localtime.return_value = timezone.make_aware(datetime(2026, 12, 10, 0, 50))

        call_command('backup_database', if_due=True)

        create.assert_not_called()
