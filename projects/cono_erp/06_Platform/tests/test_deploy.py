# -*- coding: utf-8 -*-
"""推送脚本测试。真 robocopy 只在 Windows 上有，这里测参数拼装和分支。"""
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

from tools import deploy_push  # noqa: E402


class CommandTest(unittest.TestCase):

    def test_unc_path(self):
        self.assertEqual(deploy_push.unc_path("192.168.1.50", "D$\\cono_erp"),
                         "\\\\192.168.1.50\\D$\\cono_erp")

    def test_unc_path_strips_backslashes(self):
        self.assertEqual(deploy_push.unc_path("\\host\\", "\\D$\\x\\"),
                         "\\\\host\\D$\\x")

    def test_unc_path_rejects_empty(self):
        with self.assertRaises(ValueError):
            deploy_push.unc_path("", "D$")
        with self.assertRaises(ValueError):
            deploy_push.unc_path("host", "")

    def test_share_root(self):
        self.assertEqual(deploy_push.share_root("\\\\host\\D$\\a\\b"),
                         "\\\\host\\D$")

    def test_default_args_are_incremental(self):
        args = deploy_push.robocopy_args("C:\\src", "\\\\h\\D$\\dst")
        self.assertIn("/E", args)
        self.assertNotIn("/MIR", args)
        self.assertNotIn("/L", args)
        self.assertEqual(args[:2], ["C:\\src", "\\\\h\\D$\\dst"])

    def test_mirror_and_dry_run_flags(self):
        args = deploy_push.robocopy_args("C:\\src", "\\\\h\\D$\\dst",
                                         mirror=True, dry_run=True, threads=16)
        self.assertIn("/MIR", args)
        self.assertIn("/L", args)
        self.assertIn("/MT:16", args)

    def test_excludes_protect_remote_state(self):
        args = deploy_push.robocopy_args("C:\\src", "\\\\h\\D$\\dst")
        for name in ("config.ini", "*.db", "logs", "__pycache__"):
            self.assertIn(name, args)

    def test_same_source_and_destination_rejected(self):
        here = os.getcwd()
        with self.assertRaises(ValueError):
            deploy_push.robocopy_args(here, here)

    def test_exit_codes(self):
        for code in range(0, 8):
            ok, _text = deploy_push.exit_meaning(code)
            self.assertTrue(ok, code)
        for code in (8, 16):
            ok, text = deploy_push.exit_meaning(code)
            self.assertFalse(ok, code)
            self.assertTrue(text)


class MainTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.source = os.path.join(self.tmp, "src")
        os.makedirs(self.source)
        self.dest = os.path.join(self.tmp, "dst")

    def run_main(self, *args):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = deploy_push.main(list(args))
        return code, buffer.getvalue()

    def test_print_only_needs_no_password(self):
        code, output = self.run_main("--source", self.source,
                                     "--dest", "\\\\h\\D$\\x",
                                     "--user", "h\\Administrator", "--print-only")
        self.assertEqual(code, 0)
        self.assertIn("robocopy", output)
        self.assertIn("net use", output)
        self.assertIn("<密码>", output)

    def test_missing_destination_arguments(self):
        code, output = self.run_main("--source", self.source)
        self.assertEqual(code, 2)
        self.assertIn("--dest", output)

    def test_mirror_requires_confirmation(self):
        code, output = self.run_main("--source", self.source, "--dest", self.dest,
                                     "--mirror")
        self.assertEqual(code, 2)
        self.assertIn("--yes", output)

    def test_user_without_password(self):
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        code, output = self.run_main("--source", self.source,
                                     "--dest", "\\\\h\\D$\\x",
                                     "--user", "h\\Administrator")
        self.assertEqual(code, 2)
        self.assertIn("CONO_ERP_DEPLOY_PASSWORD", output)

    def test_missing_source(self):
        code, output = self.run_main("--source", os.path.join(self.tmp, "nope"),
                                     "--dest", self.dest)
        self.assertEqual(code, 2)
        self.assertIn("源目录不存在", output)

    def test_dry_run_does_not_call_robocopy(self):
        with mock.patch.object(deploy_push.subprocess, "run") as fake:
            code, output = self.run_main("--source", self.source,
                                         "--dest", self.dest, "--dry-run")
        self.assertEqual(code, 0)
        fake.assert_not_called()
        self.assertIn("/L", output)

    def test_missing_robocopy_is_reported(self):
        with mock.patch.object(deploy_push.subprocess, "run",
                               side_effect=FileNotFoundError):
            code, output = self.run_main("--source", self.source, "--dest", self.dest)
        self.assertEqual(code, 2)
        self.assertIn("robocopy", output)

    def test_failed_copy_returns_one(self):
        fake = mock.Mock(returncode=8, stdout="ERROR 32 file in use")
        with mock.patch.object(deploy_push.subprocess, "run", return_value=fake):
            code, output = self.run_main("--source", self.source, "--dest", self.dest)
        self.assertEqual(code, 1)
        self.assertIn("复制失败", output)

    def test_successful_copy_returns_zero(self):
        fake = mock.Mock(returncode=1, stdout="Copied 12 files")
        with mock.patch.object(deploy_push.subprocess, "run", return_value=fake):
            code, output = self.run_main("--source", self.source, "--dest", self.dest)
        self.assertEqual(code, 0)
        self.assertIn("已复制文件", output)


if __name__ == "__main__":
    unittest.main()
