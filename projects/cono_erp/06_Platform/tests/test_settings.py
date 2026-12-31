# -*- coding: utf-8 -*-
"""配置加载测试。"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.settings import ConfigError, Settings  # noqa: E402

CONFIG = """
[source]
server = 192.168.1.201
database = AIS20240315112719
driver = SQL Server Native Client 10.0
user = %(user)s
password_env = CONO_ERP_TEST_SOURCE_PWD
timeout_seconds = 5
page_size = 500

[target]
server = 127.0.0.1\\CONOERP
database = ConoErp
driver = ODBC Driver 17 for SQL Server
user = cono_erp_app
password_env = CONO_ERP_TEST_TARGET_PWD

[api]
port = 8002

[logging]
directory = logs
level = debug
keep_days = 30
"""


class SettingsTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = os.path.join(self.tmp, "config.ini")

    def write(self, user="cono_erp_reader"):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(CONFIG % {"user": user})

    def test_loads_all_sections(self):
        self.write()
        settings = Settings.load(self.path)
        self.assertEqual(settings.source.database, "AIS20240315112719")
        self.assertEqual(settings.source.page_size, 500)
        self.assertEqual(settings.source.timeout_seconds, 5)
        self.assertEqual(settings.api.port, 8002)
        self.assertEqual(settings.api.host, "0.0.0.0")
        self.assertEqual(settings.logging.level, "DEBUG")
        self.assertEqual(settings.logging.keep_days, 30)
        self.assertTrue(settings.logging.directory.endswith("logs"))

    def test_gbk_config_loads(self):
        # 记事本在中文 Windows 上存成 ANSI，配置不能因此读不了
        with open(self.path, "wb") as handle:
            handle.write((CONFIG % {"user": "cono_erp_reader"}).encode("gbk"))
        settings = Settings.load(self.path)
        self.assertEqual(settings.api.port, 8002)

    def test_broken_encoding_raises_config_error(self):
        with open(self.path, "wb") as handle:
            handle.write("没有段头".encode("utf-8") + b"\xff\xfe\xff")
        with self.assertRaises(ConfigError):
            Settings.load(self.path)

    def test_log_dir_next_to_config_outside_project(self):
        # --config 指向别处时，日志放在配置文件旁边，不要跑到盘根
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "cono.ini")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(CONFIG % {"user": "u"})
            settings = Settings.load(path)
            self.assertEqual(settings.logging.directory, os.path.join(tmp, "logs"))

    def test_log_dir_under_config_dir_uses_project_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "config"))
            path = os.path.join(tmp, "config", "config.ini")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(CONFIG % {"user": "u"})
            settings = Settings.load(path)
            self.assertEqual(settings.logging.directory, os.path.join(tmp, "logs"))

    def test_cors_origins_default_empty(self):
        self.write()
        self.assertEqual(Settings.load(self.path).api.cors_origins, "")

    def test_cors_origins_from_config(self):
        self.write()
        with open(self.path, encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace("[api]\nport = 8002",
                            "[api]\nport = 8002\n"
                            "cors_origins = http://192.168.1.50:8080, http://localhost:5173")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)
        settings = Settings.load(self.path)
        self.assertIn("192.168.1.50:8080", settings.api.cors_origins)

    def test_password_comes_from_environment(self):
        self.write()
        settings = Settings.load(self.path)
        os.environ["CONO_ERP_TEST_SOURCE_PWD"] = "secret"
        try:
            self.assertEqual(settings.source.password, "secret")
        finally:
            del os.environ["CONO_ERP_TEST_SOURCE_PWD"]

    def test_missing_password_env_raises(self):
        self.write()
        settings = Settings.load(self.path)
        os.environ.pop("CONO_ERP_TEST_SOURCE_PWD", None)
        with self.assertRaises(ConfigError):
            _ = settings.source.password

    def test_target_url_escapes_special_characters(self):
        self.write()
        settings = Settings.load(self.path)
        url = settings.target.url(password="p@ss:word;1")
        # 密码不参与字符串比较，只校验结构字段
        self.assertEqual(url.drivername, "mssql+pyodbc")
        self.assertEqual(url.database, settings.target.database)
        self.assertEqual(url.username, settings.target.user)
        self.assertEqual(url.password, "p@ss:word;1")
        self.assertEqual(url.query["driver"], settings.target.driver)
        # str() 必须隐藏密码，避免写进日志
        self.assertNotIn("p@ss:word;1", str(url))

    def test_target_url_override_needs_no_password(self):
        # 本地开发用 sqlite 时不该强制要求平台库密码环境变量
        self.write()
        with open(self.path, encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace("[target]\n", "[target]\nurl = sqlite:///./dev.db\n")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)
        settings = Settings.load(self.path)
        self.assertEqual(settings.target.url(), "sqlite:///./dev.db")

    def test_encrypt_option_reaches_connections(self):
        # ODBC Driver 18 默认强制加密，连 SQL Server 2008 R2 必须能关掉
        self.write()
        with open(self.path, encoding="utf-8") as handle:
            text = handle.read()
        text = text.replace("password_env = CONO_ERP_TEST_TARGET_PWD",
                            "password_env = CONO_ERP_TEST_TARGET_PWD\nencrypt = no")
        text = text.replace("password_env = CONO_ERP_TEST_SOURCE_PWD",
                            "password_env = CONO_ERP_TEST_SOURCE_PWD\nencrypt = no")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(text)
        settings = Settings.load(self.path)
        self.assertEqual(settings.target.url(password="x").query["Encrypt"], "no")
        self.assertEqual(settings.source.encrypt, "no")

    def test_sa_account_rejected(self):
        self.write(user="sa")
        with self.assertRaises(ConfigError) as ctx:
            Settings.load(self.path)
        self.assertIn("sa", str(ctx.exception))

    def test_missing_file_raises(self):
        with self.assertRaises(ConfigError):
            Settings.load(os.path.join(self.tmp, "nope.ini"))

    def test_missing_required_option_raises(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("[source]\nserver = x\n")
        with self.assertRaises(ConfigError):
            Settings.load(self.path)


if __name__ == "__main__":
    unittest.main()
