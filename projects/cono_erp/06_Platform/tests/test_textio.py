# -*- coding: utf-8 -*-
"""按实际编码读配置：记事本在中文 Windows 上会存成 GBK。"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.textio import TextDecodeError, read_text, write_text  # noqa: E402

TEXT = "; 中文注释\n[api]\nhost = 0.0.0.0\n"


class ReadTextTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = os.path.join(self.tmp, "config.ini")

    def write(self, encoding):
        with open(self.path, "wb") as handle:
            handle.write(TEXT.encode(encoding))

    def test_reads_utf8(self):
        self.write("utf-8")
        text, encoding = read_text(self.path)
        self.assertEqual(text, TEXT)
        self.assertEqual(encoding, "utf-8-sig")

    def test_reads_utf8_with_bom(self):
        self.write("utf-8-sig")
        text, encoding = read_text(self.path)
        self.assertEqual(text, TEXT)
        self.assertEqual(encoding, "utf-8-sig")

    def test_reads_gbk(self):
        self.write("gbk")
        text, encoding = read_text(self.path)
        self.assertEqual(text, TEXT)
        self.assertEqual(encoding, "gbk")

    def test_plain_ascii_reads_as_utf8(self):
        with open(self.path, "wb") as handle:
            handle.write(b"[api]\nhost = 0.0.0.0\n")
        text, encoding = read_text(self.path)
        self.assertIn("host = 0.0.0.0", text)
        self.assertEqual(encoding, "utf-8-sig")


    def test_mixed_encoding_raises(self):
        # 一半 UTF-8 一半 GBK：谁都解不开，必须报错而不是变成乱码
        with open(self.path, "wb") as handle:
            handle.write("中文".encode("utf-8") + "中文".encode("gbk") + b"\xff\xfe")
        with self.assertRaises(TextDecodeError):
            read_text(self.path)


class WriteTextTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.path = os.path.join(self.tmp, "config.ini")

    def test_write_keeps_gbk(self):
        write_text(self.path, TEXT, "gbk")
        with open(self.path, "rb") as handle:
            data = handle.read()
        self.assertEqual(data.decode("gbk"), TEXT)
        with self.assertRaises(UnicodeDecodeError):
            data.decode("utf-8")

    def test_write_uses_lf(self):
        write_text(self.path, "a\nb\n", "utf-8")
        with open(self.path, "rb") as handle:
            self.assertNotIn(b"\r\n", handle.read())


if __name__ == "__main__":
    unittest.main()
