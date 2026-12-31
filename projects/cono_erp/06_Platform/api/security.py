# -*- coding: utf-8 -*-
"""密钥比较与 Cookie 值。集中一处，避免每处各写一遍踩同样的坑。"""
from __future__ import annotations

import hashlib
import secrets


def key_digest(text):
    """密钥的 SHA-256 十六进制值。Cookie 里只放它，不放密钥本身。

    Cookie 头只能装 latin-1，密钥含中文时直接塞进 Cookie 会抛 UnicodeEncodeError。
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def same_secret(supplied, expected):
    """常数时间比较。字符串含中文时 compare_digest 会抛 TypeError，先转字节。"""
    if not supplied:
        return False
    return secrets.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8"))
