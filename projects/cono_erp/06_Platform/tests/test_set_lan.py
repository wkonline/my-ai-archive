# -*- coding: utf-8 -*-
"""tools/set_lan.py 测试：改配置但不破坏注释。"""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools import set_lan  # noqa: E402

CONFIG = """; 顶部注释
[source]
server = 192.168.1.201
database = AIS20240315112719

[api]
host = 127.0.0.1
port = 8001
; 允许访问的网段
allowed_networks =

[logging]
directory = logs
"""


class UpdateIniTest(unittest.TestCase):

    def test_changes_host_only(self):
        text, changes = set_lan.update_ini(CONFIG, {"host": "0.0.0.0"})
        self.assertEqual(changes, [("host", "127.0.0.1", "0.0.0.0")])
        self.assertIn("host = 0.0.0.0", text)

    def test_comments_and_other_sections_survive(self):
        text, _ = set_lan.update_ini(CONFIG, {"host": "0.0.0.0"})
        self.assertIn("; 顶部注释", text)
        self.assertIn("; 允许访问的网段", text)
        self.assertIn("[source]", text)
        self.assertIn("server = 192.168.1.201", text)
        self.assertIn("[logging]", text)

    def test_same_value_is_not_a_change(self):
        _, changes = set_lan.update_ini(CONFIG, {"host": "127.0.0.1"})
        self.assertEqual(changes, [])

    def test_missing_key_is_inserted_in_section(self):
        text, changes = set_lan.update_ini(CONFIG, {"cors_origins": "http://a:1"})
        self.assertEqual(changes, [("cors_origins", "", "http://a:1")])
        lines = text.splitlines()
        index = lines.index("cors_origins = http://a:1")
        # 插在 [api] 段内，别落到 [logging] 后面
        self.assertLess(index, lines.index("[logging]"))
        self.assertGreater(index, lines.index("[api]"))

    def test_missing_api_section_raises(self):
        with self.assertRaises(set_lan.EditError):
            set_lan.update_ini("[source]\nserver = x\n", {"host": "0.0.0.0"})

    def test_trailing_newline_kept(self):
        text, _ = set_lan.update_ini(CONFIG, {"host": "0.0.0.0"})
        self.assertTrue(text.endswith("\n"))


class ValueTest(unittest.TestCase):

    def test_rejects_bad_port(self):
        for value in ("abc", "0", "70000"):
            with self.subTest(port=value):
                with self.assertRaises(set_lan.EditError):
                    set_lan._check_port(value)

    def test_rejects_bad_host(self):
        with self.assertRaises(set_lan.EditError):
            set_lan._check_host("192.168.1")

    def test_rejects_bad_network(self):
        with self.assertRaises(set_lan.EditError):
            set_lan._check_networks("192.168.1.0/99")

    def test_auto_networks_from_local_address(self):
        with mock.patch.object(set_lan, "lan_addresses",
                               return_value=["192.168.1.158"]):
            self.assertEqual(set_lan.auto_networks(), "192.168.1.0/24")

    def test_auto_networks_without_address(self):
        with mock.patch.object(set_lan, "lan_addresses", return_value=[]):
            self.assertEqual(set_lan.auto_networks(), "")

    def test_empty_networks_gets_filled(self):
        args = _args(host="0.0.0.0", port="8001", networks=None)
        with mock.patch.object(set_lan, "lan_addresses",
                               return_value=["10.0.0.5"]):
            values = set_lan.build_values(args, {"allowed_networks": ""})
        self.assertEqual(values["allowed_networks"], "10.0.0.0/24")

    def test_existing_networks_untouched(self):
        args = _args(host="0.0.0.0", port="8001", networks=None)
        values = set_lan.build_values(args, {"allowed_networks": "192.168.1.0/24"})
        self.assertNotIn("allowed_networks", values)


def _args(host, port, networks):
    return set_lan.argparse.Namespace(host=host, port=port, networks=networks,
                                      apply=False, config=None)


class MainTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = os.path.join(self.tmp, "config.ini")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write(CONFIG)

    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            return set_lan.main(argv)

    def test_preview_does_not_write(self):
        code = self.run_main(["--config", self.path, "--host", "0.0.0.0"])
        self.assertEqual(code, 0)
        with open(self.path, encoding="utf-8") as handle:
            self.assertIn("host = 127.0.0.1", handle.read())
        self.assertFalse(os.path.exists(self.path + ".bak"))

    def test_apply_writes_and_backs_up(self):
        code = self.run_main(["--config", self.path, "--host", "0.0.0.0",
                              "--networks", "192.168.1.0/24", "--apply"])
        self.assertEqual(code, 0)
        with open(self.path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("host = 0.0.0.0", text)
        self.assertIn("allowed_networks = 192.168.1.0/24", text)
        self.assertTrue(os.path.exists(self.path + ".bak"))

    def test_gbk_config_is_edited_and_stays_gbk(self):
        with open(self.path, "wb") as handle:
            handle.write(CONFIG.encode("gbk"))
        code = self.run_main(["--config", self.path, "--host", "0.0.0.0",
                              "--networks", "192.168.1.0/24", "--apply"])
        self.assertEqual(code, 0)
        with open(self.path, "rb") as handle:
            data = handle.read()
        text = data.decode("gbk")
        self.assertIn("host = 0.0.0.0", text)
        self.assertIn("; 顶部注释", text)
        with self.assertRaises(UnicodeDecodeError):
            data.decode("utf-8")

    def test_broken_structure_is_refused_without_rebuild(self):
        with open(self.path, "wb") as handle:
            handle.write("没有段头的一行中文".encode("gbk"))
        code = self.run_main(["--config", self.path, "--host", "0.0.0.0",
                              "--apply"])
        self.assertEqual(code, 3)
        with open(self.path, "rb") as handle:
            self.assertEqual(handle.read(), "没有段头的一行中文".encode("gbk"))

    def test_rebuild_replaces_broken_file_and_keeps_backup(self):
        with open(self.path, "wb") as handle:
            handle.write(b"broken, no section header")
        code = self.run_main(["--config", self.path, "--host", "0.0.0.0",
                              "--networks", "192.168.1.0/24", "--apply",
                              "--rebuild"])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(self.path + ".broken.bak"))
        with open(self.path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("[source]", text)
        self.assertIn("host = 0.0.0.0", text)
        self.assertIn("allowed_networks = 192.168.1.0/24", text)

    def test_missing_config_returns_two(self):
        code = self.run_main(["--config", os.path.join(self.tmp, "nope.ini")])
        self.assertEqual(code, 2)

    def test_bad_network_returns_two_and_keeps_file(self):
        code = self.run_main(["--config", self.path, "--networks", "nope",
                              "--apply"])
        self.assertEqual(code, 2)
        with open(self.path, encoding="utf-8") as handle:
            self.assertIn("allowed_networks =", handle.read())


if __name__ == "__main__":
    unittest.main()
