"""按实际情况读配置文件。

Windows 上记事本可能把文件存成 ANSI（中文系统就是 GBK），直接按 UTF-8 读会
在中文注释处抛 UnicodeDecodeError。这里先试 UTF-8（含 BOM），再试 GBK。
"""
from __future__ import annotations

ENCODINGS = ("utf-8-sig", "gbk")


class TextDecodeError(Exception):
    """文件既不是 UTF-8 也不是 GBK，多半被编辑器存坏了。"""


def read_text(path):
    """返回 (文本, 实际编码)。两种都解不开就报错，不用 latin-1 硬解成乱码。"""
    with open(path, "rb") as handle:
        data = handle.read()
    for encoding in ENCODINGS:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise TextDecodeError(
        "%s 既不是 UTF-8 也不是 GBK，可能被编辑器转码时弄坏了" % path)


def write_text(path, text, encoding="utf-8"):
    with open(path, "w", encoding=encoding, newline="\n") as handle:
        handle.write(text)
