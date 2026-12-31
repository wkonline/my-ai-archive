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

    def test_password_file_is_never_pushed(self):
        # config\env.bat 存密码，推到别的机器等于把密码抄过去
        args = deploy_push.rsync_args("/src", "/dst")
        self.assertIn("env.bat", args)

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
                                     "--transport", "robocopy",
                                     "--user", "h\\Administrator", "--print-only")
        self.assertEqual(code, 0)
        self.assertIn("robocopy", output)
        self.assertIn("net use", output)
        self.assertIn("<密码>", output)

    def test_missing_destination_arguments(self):
        code, output = self.run_main("--source", self.source,
                                     "--transport", "robocopy")
        self.assertEqual(code, 2)
        self.assertIn("--dest", output)

    def test_mirror_requires_confirmation(self):
        code, output = self.run_main("--source", self.source, "--dest", self.dest,
                                     "--transport", "robocopy", "--mirror")
        self.assertEqual(code, 2)
        self.assertIn("--yes", output)

    def test_user_without_password(self):
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        with mock.patch.object(deploy_push.sys.stdin, "isatty", return_value=False):
            code, output = self.run_main("--source", self.source,
                                         "--dest", "\\\\h\\D$\\x",
                                         "--transport", "robocopy",
                                         "--user", "h\\Administrator")
        self.assertEqual(code, 2)
        self.assertIn("CONO_ERP_DEPLOY_PASSWORD", output)

    def test_missing_source(self):
        code, output = self.run_main("--source", os.path.join(self.tmp, "nope"),
                                     "--dest", self.dest,
                                     "--transport", "robocopy")
        self.assertEqual(code, 2)
        self.assertIn("源目录不存在", output)

    def test_dry_run_does_not_call_robocopy(self):
        with mock.patch.object(deploy_push.subprocess, "run") as fake:
            code, output = self.run_main("--source", self.source,
                                         "--dest", self.dest,
                                         "--transport", "robocopy", "--dry-run")
        self.assertEqual(code, 0)
        fake.assert_not_called()
        self.assertIn("/L", output)

    def test_missing_robocopy_is_reported(self):
        with mock.patch.object(deploy_push.subprocess, "run",
                               side_effect=FileNotFoundError):
            code, output = self.run_main("--source", self.source, "--dest", self.dest,
                                         "--transport", "robocopy")
        self.assertEqual(code, 2)
        self.assertIn("robocopy", output)

    def test_failed_copy_returns_one(self):
        fake = mock.Mock(returncode=8, stdout="ERROR 32 file in use")
        with mock.patch.object(deploy_push.subprocess, "run", return_value=fake):
            code, output = self.run_main("--source", self.source, "--dest", self.dest,
                                         "--transport", "robocopy")
        self.assertEqual(code, 1)
        self.assertIn("复制失败", output)

    def test_plan_shows_script_version(self):
        self.assertTrue(deploy_push.SCRIPT_VERSION)
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            deploy_push.print_plan("/src", "/dst", False, "smb")
        self.assertIn("脚本版本 %s" % deploy_push.SCRIPT_VERSION, buffer.getvalue())

    def test_default_transport_follows_platform(self):
        self.assertEqual(deploy_push.default_transport(),
                         "robocopy" if os.name == "nt" else "smb")

    def test_smb_split(self):
        self.assertEqual(deploy_push.smb_split("D$/cono_erp/06_Platform"),
                         ("D$", "cono_erp/06_Platform"))
        self.assertEqual(deploy_push.smb_split("D$\\cono_erp\\x"),
                         ("D$", "cono_erp/x"))
        self.assertEqual(deploy_push.smb_split("D$"), ("D$", ""))
        with self.assertRaises(ValueError):
            deploy_push.smb_split("")

    def test_smb_user_drops_host_prefix(self):
        self.assertEqual(deploy_push.smb_user("192.168.1.158\\Administrator",
                                              "192.168.1.158"), "Administrator")
        self.assertEqual(deploy_push.smb_user("192.168.1.158/Administrator",
                                              "192.168.1.158"), "Administrator")
        self.assertEqual(deploy_push.smb_user("Administrator", "192.168.1.158"),
                         "Administrator")

    def test_mount_command_has_no_duplicated_host(self):
        command = deploy_push.mount_command("10.0.0.5", "D$",
                                            "10.0.0.5\\Administrator",
                                            "pw", "/tmp/mnt")
        self.assertEqual(command[1], "//Administrator:pw@10.0.0.5/D$")

    def test_rsync_args_excludes_and_slash(self):
        args = deploy_push.rsync_args("/src", "/mnt/dst")
        self.assertIn("--exclude", args)
        self.assertIn("config.ini", args)
        self.assertIn("logs/", args)
        self.assertTrue(args[-2].endswith("/"), args[-2])
        self.assertEqual(args[-1], "/mnt/dst")
        self.assertNotIn("--delete", args)

    def test_rsync_mirror_and_dry_run(self):
        args = deploy_push.rsync_args("/src", "/mnt/dst", mirror=True, dry_run=True)
        self.assertIn("--delete", args)
        self.assertIn("--dry-run", args)

    def test_rsync_itemizes_changes(self):
        args = deploy_push.rsync_args("/src", "/mnt/dst")
        self.assertIn("-i", args)

    def test_summarize_rsync(self):
        output = ">f+++++++++ api/main.py\n>f.st...... core/store.py\n" \
                 "*deleting old.py\n>d+++++++++ newdir/\n"
        self.assertEqual(deploy_push.summarize_rsync(output), (3, 1))
        self.assertEqual(deploy_push.summarize_rsync(""), (0, 0))

    def test_robocopy_lists_copied_files(self):
        args = deploy_push.robocopy_args("/src", "/dst")
        self.assertNotIn("/NFL", args)

    def test_rsync_exit_codes(self):
        self.assertTrue(deploy_push.rsync_meaning(0)[0])
        self.assertTrue(deploy_push.rsync_meaning(24)[0])
        self.assertFalse(deploy_push.rsync_meaning(23)[0])
        self.assertFalse(deploy_push.rsync_meaning(1)[0])


    def test_successful_copy_returns_zero(self):
        fake = mock.Mock(returncode=1, stdout="Copied 12 files")
        with mock.patch.object(deploy_push.subprocess, "run", return_value=fake):
            code, output = self.run_main("--source", self.source, "--dest", self.dest,
                                         "--transport", "robocopy")
        self.assertEqual(code, 0)
        self.assertIn("已复制文件", output)


class SmbTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.source = os.path.join(self.tmp, "src")
        os.makedirs(self.source)

    def run_main(self, *args):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = deploy_push.main(list(args))
        return code, buffer.getvalue()

    def test_print_only_shows_mount_rsync_umount(self):
        code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                     "--path", "D$/cono_erp", "--transport", "smb",
                                     "--user", "Administrator", "--print-only")
        self.assertEqual(code, 0)
        self.assertIn("mount_smbfs", output)
        self.assertIn("rsync", output)
        self.assertIn("umount", output)
        self.assertIn("<密码>", output)

    def test_smb_requires_user_or_mountpoint(self):
        code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                     "--path", "D$/x", "--transport", "smb")
        self.assertEqual(code, 2)
        self.assertIn("--user", output)

    def test_dry_run_without_user_still_shows_plan(self):
        code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                     "--path", "D$/cono_erp", "--transport", "smb",
                                     "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("<账号>", output)
        self.assertIn("--dry-run", output)

    def test_smb_requires_password_when_not_interactive(self):
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        with mock.patch.object(deploy_push.sys.stdin, "isatty", return_value=False):
            code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                         "--path", "D$/x", "--transport", "smb",
                                         "--user", "Administrator")
        self.assertEqual(code, 2)
        self.assertIn("CONO_ERP_DEPLOY_PASSWORD", output)

    def test_password_is_prompted_when_interactive(self):
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        with mock.patch.object(deploy_push.sys.stdin, "isatty", return_value=True), \
                mock.patch.object(deploy_push.getpass, "getpass", return_value="typed-pw") as ask, \
                mock.patch.object(deploy_push, "run", return_value=(0, "")) as fake_run, \
                mock.patch.object(deploy_push.shutil, "which", return_value="/usr/bin/rsync"):
            code, _output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                          "--path", "D$/cono_erp", "--transport", "smb",
                                          "--user", "Administrator")
        self.assertEqual(code, 0)
        ask.assert_called_once()
        mount = fake_run.call_args_list[0][0][0]
        self.assertIn("typed-pw", mount[1])

    def test_env_password_wins_over_prompt(self):
        os.environ["CONO_ERP_DEPLOY_PASSWORD"] = "env-pw"
        try:
            with mock.patch.object(deploy_push.getpass, "getpass") as ask:
                password = deploy_push.resolve_password(
                    deploy_push.build_parser().parse_args([]))
            self.assertEqual(password, "env-pw")
            ask.assert_not_called()
        finally:
            os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)

    def test_password_absent_without_tty(self):
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        with mock.patch.object(deploy_push.sys.stdin, "isatty", return_value=False):
            self.assertIsNone(deploy_push.resolve_password(
                deploy_push.build_parser().parse_args([])))

    def test_mountpoint_skips_mount_and_umount(self):
        os.environ["CONO_ERP_DEPLOY_PASSWORD"] = "pw"
        calls = []

        def fake_run(command, dry_run=False):
            calls.append(command)
            return 0, ""

        with mock.patch.object(deploy_push, "run", side_effect=fake_run), \
                mock.patch.object(deploy_push.shutil, "which", return_value="/usr/bin/rsync"):
            code, _output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                          "--path", "D$/cono_erp", "--transport", "smb",
                                          "--user", "Administrator",
                                          "--mountpoint", self.tmp)
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "rsync")
        self.assertTrue(calls[0][-1].startswith(self.tmp))

    def test_reports_how_many_files_copied(self):
        with mock.patch.object(deploy_push, "run",
                               return_value=(0, ">f+++++++++ a.py\n>f+++++++++ b.py")), \
                mock.patch.object(deploy_push.shutil, "which", return_value="/usr/bin/rsync"):
            code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                         "--path", "D$/cono_erp", "--transport", "smb",
                                         "--mountpoint", self.tmp)
        self.assertEqual(code, 0)
        self.assertIn("本次复制 2 个文件", output)

    def test_reports_nothing_to_sync(self):
        with mock.patch.object(deploy_push, "run", return_value=(0, "")), \
                mock.patch.object(deploy_push.shutil, "which", return_value="/usr/bin/rsync"):
            code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                         "--path", "D$/cono_erp", "--transport", "smb",
                                         "--mountpoint", self.tmp)
        self.assertEqual(code, 0)
        self.assertIn("没有需要同步的文件", output)

    def test_destination_directories_are_created(self):
        os.environ["CONO_ERP_DEPLOY_PASSWORD"] = "pw"
        with mock.patch.object(deploy_push, "run", return_value=(0, "")), \
                mock.patch.object(deploy_push.shutil, "which", return_value="/usr/bin/rsync"):
            code, _output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                          "--path", "D$/cono_erp/deep/path",
                                          "--transport", "smb",
                                          "--user", "Administrator",
                                          "--mountpoint", self.tmp)
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.isdir(
            os.path.join(self.tmp, "cono_erp", "deep", "path")))

    def test_mount_failure_returns_one(self):
        os.environ["CONO_ERP_DEPLOY_PASSWORD"] = "pw"
        with mock.patch.object(deploy_push, "run", return_value=(77, "Permission denied")), \
                mock.patch.object(deploy_push.shutil, "which", return_value="/usr/bin/rsync"):
            code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                         "--path", "D$/cono_erp", "--transport", "smb",
                                         "--user", "Administrator")
        os.environ.pop("CONO_ERP_DEPLOY_PASSWORD", None)
        self.assertEqual(code, 1)
        self.assertIn("挂载失败", output)

    def test_dry_run_does_not_call_external_commands(self):
        with mock.patch.object(deploy_push.subprocess, "run") as fake:
            code, output = self.run_main("--source", self.source, "--host", "10.0.0.5",
                                         "--path", "D$/cono_erp", "--transport", "smb",
                                         "--user", "Administrator", "--dry-run")
        self.assertEqual(code, 0)
        fake.assert_not_called()
        self.assertIn("--dry-run", output)

if __name__ == "__main__":
    unittest.main()
