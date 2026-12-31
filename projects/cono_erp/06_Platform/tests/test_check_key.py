# -*- coding: utf-8 -*-
"""密钥自查：指纹不泄露原文，占位值能被认出来。"""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.settings import looks_like_placeholder  # noqa: E402
from tools import check_key  # noqa: E402


class FingerprintTest(unittest.TestCase):

    def test_same_value_same_fingerprint(self):
        self.assertEqual(check_key.fingerprint("abc123"),
                         check_key.fingerprint("abc123"))

    def test_different_value_different_fingerprint(self):
        self.assertNotEqual(check_key.fingerprint("abc123"),
                            check_key.fingerprint("abc124"))

    def test_fingerprint_does_not_leak_value(self):
        self.assertNotIn("secret", check_key.fingerprint("secret-value"))


class PlaceholderTest(unittest.TestCase):

    def test_example_values_are_placeholders(self):
        for value in ("CHANGE_ME_random_ascii_32_chars",
                      "CHANGE_ME_another_random_ascii_32_chars",
                      "change-me-please", "changeme"):
            with self.subTest(value=value):
                self.assertTrue(looks_like_placeholder(value))

    def test_real_keys_are_not_placeholders(self):
        for value in ("o9OGUq0Ff7BiVd6zKzpynLxr2IrW8CS", "abc123", ""):
            with self.subTest(value=value):
                self.assertFalse(looks_like_placeholder(value))


class DescribeTest(unittest.TestCase):

    def test_unset_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            line, value = check_key.describe("CONO_ERP_ADMIN_KEY")
        self.assertIn("未设置", line)
        self.assertIsNone(value)

    def test_set_key_shows_length_and_fingerprint(self):
        with mock.patch.dict(os.environ, {"CONO_ERP_ADMIN_KEY": "abc123"}):
            line, value = check_key.describe("CONO_ERP_ADMIN_KEY")
        self.assertIn("长度 6", line)
        self.assertIn(check_key.fingerprint("abc123"), line)
        self.assertNotIn("abc123", line)
        self.assertEqual(value, "abc123")

    def test_placeholder_is_flagged(self):
        with mock.patch.dict(os.environ, {"CONO_ERP_ADMIN_KEY": "CHANGE_ME_x"}):
            line, _ = check_key.describe("CONO_ERP_ADMIN_KEY")
        self.assertIn("占位值", line)


if __name__ == "__main__":
    unittest.main()
