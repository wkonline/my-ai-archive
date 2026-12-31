# -*- coding: utf-8 -*-
"""连通性自检脚本的行为测试：没有驱动、没有数据库时也不能崩。"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools import check_conn  # noqa: E402

CONFIG = """
[source]
server = 192.168.1.201
database = AIS20240315112719
driver = ODBC Driver 17 for SQL Server
user = cono_erp_reader
password_env = CONO_ERP_CHECK_SOURCE_PWD

[target]
url = sqlite:///{db}
server = unused
database = ConoErp
driver = ODBC Driver 17 for SQL Server
user = cono_erp_app
password_env = CONO_ERP_CHECK_TARGET_PWD

[api]
port = 8001

[logging]
directory = {logs}
"""


class CheckConnTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = os.path.join(self.tmp, "config.ini")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(CONFIG.format(db=os.path.join(self.tmp, "t.db"),
                                       logs=os.path.join(self.tmp, "logs")))
        for name in ("CONO_ERP_CHECK_SOURCE_PWD", "CONO_ERP_CHECK_TARGET_PWD"):
            os.environ.pop(name, None)

    def run_tool(self, *args):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = check_conn.main(list(args))
        return code, buffer.getvalue()

    def test_missing_config_returns_2(self):
        code, output = self.run_tool("--config", os.path.join(self.tmp, "nope.ini"))
        self.assertEqual(code, 2)
        self.assertIn("config.example.ini", output)

    def test_reports_missing_password_without_crashing(self):
        code, output = self.run_tool("--config", self.path)
        self.assertEqual(code, 1)
        self.assertIn("CONO_ERP_CHECK_TARGET_PWD", output)
        self.assertIn("结论", output)

    def test_target_ok_with_sqlite(self):
        # 源库必然失败（沙箱里没有 SQL Server），平台库这条要能报成功
        _code, output = self.run_tool("--config", self.path)
        self.assertIn("已有表", output)
        self.assertIn("init-db", output)


if __name__ == "__main__":
    unittest.main()
