"""按实际情况读配置文件。

Windows 上记事本可能把文件存成 ANSI（中文系统就是 GBK），直接按 UTF-8 读会
在中文注释处抛 UnicodeDecodeError。这里先试 UTF-8（含 BOM），再试 GBK。
"""
from __future__ import annotations

ENCODINGS = ("utf-8-sig", "gbk")


def read_text(path):
    """返回 (文本, 实际编码)。两种都解不开时按 latin-1 兜底，至少能读到 ASCII 部分。"""
    with open(path, "rb") as handle:
        data = handle.read()
    for encoding in ENCODINGS:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1", errors="replace"), "latin-1"


def write_text(path, text, encoding="utf-8"):
    with open(path, "w", encoding=encoding, newline="\n") as handle:
        handle.write(text)
