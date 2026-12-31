# -*- coding: utf-8 -*-
"""Packaging portability checks.

pip decodes requirements files with the local code page (GBK on Chinese
Windows) and cmd.exe reads .bat files the same way. A single UTF-8 Chinese
character there breaks installation or the script. Invisible on Linux/macOS,
so a test guards it.
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PINNED = re.compile(r"^[A-Za-z0-9_.\-\[\]]+==[0-9][^\s#]*$")


def top_level(suffix):
    return [name for name in sorted(os.listdir(ROOT)) if name.endswith(suffix)]


class PackagingTest(unittest.TestCase):

    def test_requirements_are_ascii(self):
        for name in top_level(".txt"):
            with open(os.path.join(ROOT, name), "rb") as handle:
                data = handle.read()
            with self.subTest(name=name):
                data.decode("ascii")

    def test_bat_files_use_crlf(self):
        # cmd.exe 读 LF-only 的 .bat 时 goto 和 if 块会出错
        directory = os.path.join(ROOT, "tools")
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".bat"):
                continue
            with open(os.path.join(directory, name), "rb") as handle:
                data = handle.read()
            with self.subTest(name=name):
                self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_bat_files_are_ascii(self):
        directory = os.path.join(ROOT, "tools")
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".bat"):
                continue
            with open(os.path.join(directory, name), "rb") as handle:
                data = handle.read()
            with self.subTest(name=name):
                data.decode("ascii")

    def test_bat_files_use_crlf(self):
        # cmd.exe 读 LF-only 的 .bat 时 goto 和 if 块会出错
        directory = os.path.join(ROOT, "tools")
        for name in sorted(os.listdir(directory)):
            if not name.endswith(".bat"):
                continue
            with open(os.path.join(directory, name), "rb") as handle:
                data = handle.read()
            with self.subTest(name=name):
                self.assertNotIn(b"\n", data.replace(b"\r\n", b""))

    def test_requirement_lines_are_pinned(self):
        path = os.path.join(ROOT, "requirements.txt")
        with open(path, encoding="ascii") as handle:
            lines = [line.strip() for line in handle]
        for line in lines:
            if not line or line.startswith("#") or line.startswith("-r "):
                continue
            with self.subTest(line=line):
                self.assertRegex(line, PINNED)

    def test_includes_exist(self):
        for name in top_level(".txt"):
            with open(os.path.join(ROOT, name), encoding="ascii") as handle:
                for line in handle:
                    if line.startswith("-r "):
                        target = os.path.join(ROOT, line[3:].strip())
                        self.assertTrue(os.path.exists(target), target)


if __name__ == "__main__":
    unittest.main()
