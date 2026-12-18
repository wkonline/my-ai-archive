import os
import tempfile

from django.test import SimpleTestCase

from cono.tools.runtime_db import read_db_env, update_db_env


class RuntimeDbEnvTests(SimpleTestCase):
    def test_update_preserves_comments_and_other_keys(self):
        with tempfile.NamedTemporaryFile('w', suffix='.env', delete=False) as fh:
            fh.write('# primary\nDB_HOST=192.168.1.201\nDB_PORT=3306\nDB_NAME=cono\n')
            path = fh.name
        try:
            update_db_env({'DB_HOST': '192.168.1.202', 'DB_READ_ONLY': 'OFF'}, path)
            values = read_db_env(path)
            self.assertEqual(values['DB_HOST'], '192.168.1.202')
            self.assertEqual(values['DB_PORT'], '3306')
            self.assertEqual(values['DB_NAME'], 'cono')
            self.assertEqual(values['DB_READ_ONLY'], 'OFF')
            with open(path, encoding='utf-8') as fh:
                self.assertIn('# primary', fh.read())
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        finally:
            os.unlink(path)
