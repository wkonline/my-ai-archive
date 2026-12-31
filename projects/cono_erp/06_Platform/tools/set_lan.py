"""把 config.ini 的 [api] 改成本机可达的监听配置。

只改 [api] 段里的几个键，保留文件里的注释、顺序和别的段——
configparser 会把注释全丢掉，所以这里按行处理。

用法：
    python tools/set_lan.py                      # 看会改什么，不写文件
    python tools/set_lan.py --apply              # 真改，先备份成 config.ini.bak
    python tools/set_lan.py --apply --port 8100 --networks 192.168.1.0/24
"""
from __future__ import annotations

import argparse
import configparser
import ipaddress
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.netinfo import lan_addresses  # noqa: E402
from core.textio import TextDecodeError, read_text, write_text  # noqa: E402

SECTION = "api"
DEFAULT_CONFIG = os.path.join(ROOT, "config", "config.ini")
EXAMPLE_CONFIG = os.path.join(ROOT, "config", "config.example.ini")
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = "8001"


class EditError(Exception):
    """配置改不了（文件不存在、段缺失、值不合法）。"""


def _is_header(line):
    stripped = line.strip()
    return stripped.startswith("[") and stripped.endswith("]")


def _key_of(line):
    stripped = line.strip()
    if not stripped or stripped[0] in ";#" or "=" not in stripped:
        return None
    return stripped.split("=", 1)[0].strip()


def _section_bounds(lines, name):
    """返回 (段头行号, 段末行号)，段不存在返回 (None, None)。"""
    header = None
    for index, line in enumerate(lines):
        if _is_header(line):
            if header is not None:
                return header, index
            if line.strip()[1:-1].strip() == name:
                header = index
    if header is None:
        return None, None
    return header, len(lines)


def update_ini(text, values):
    """按行改 [api] 段，返回 (新文本, [(键, 旧值, 新值)])。"""
    lines = text.splitlines()
    header, end = _section_bounds(lines, SECTION)
    if header is None:
        raise EditError("配置里没有 [%s] 段" % SECTION)

    positions = {}
    for index in range(header + 1, end):
        key = _key_of(lines[index])
        if key is not None:
            positions[key] = index

    changes = []
    for key in ("host", "port", "allowed_networks", "cors_origins"):
        if key not in values:
            continue
        new = values[key]
        if key in positions:
            index = positions[key]
            old = lines[index].split("=", 1)[1].strip()
            if old == new:
                continue
            lines[index] = "%s = %s" % (key, new)
            changes.append((key, old, new))
        else:
            # 段里没这个键，插在段内最后一个非空行后面
            insert_at = header + 1
            for index in range(header + 1, end):
                if lines[index].strip():
                    insert_at = index + 1
            lines.insert(insert_at, "%s = %s" % (key, new))
            end += 1
            changes.append((key, "", new))

    return "\n".join(lines) + ("\n" if text.endswith("\n") else ""), changes


def check_structure(text):
    """结构坏了就别在上面改：没段头、被转码成一行的文件改完只会更乱。"""
    parser = configparser.ConfigParser()
    try:
        parser.read_string(text)
    except configparser.MissingSectionHeaderError:
        raise EditError("文件里没有 [段名]，内容被转码或换行丢了")
    except configparser.Error as exc:
        raise EditError("文件不是合法的 ini：%s" % exc)
    if not parser.has_section(SECTION):
        raise EditError("文件里没有 [%s] 段" % SECTION)


def _check_host(host):
    if host in ("0.0.0.0", "localhost"):
        return host
    try:
        ipaddress.ip_address(host)
    except ValueError:
        raise EditError("host 不是合法地址：%s" % host)
    return host


def _check_port(port):
    try:
        number = int(port)
    except (TypeError, ValueError):
        raise EditError("port 不是数字：%s" % port)
    if not 1 <= number <= 65535:
        raise EditError("port 超出范围：%s" % port)
    return str(number)


def _check_networks(raw):
    if not raw:
        return ""
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            ipaddress.ip_network(item, strict=False)
        except ValueError:
            raise EditError("网段写错了：%s（例：192.168.1.0/24）" % item)
    return raw.strip()


def auto_networks():
    """本机所在网段，按 /24 估。取不到地址就返回空。"""
    addresses = lan_addresses()
    if not addresses:
        return ""
    try:
        return str(ipaddress.ip_network(addresses[0] + "/24", strict=False))
    except ValueError:
        return ""


def build_values(args, current):
    """算出要写进 [api] 的值。allowed_networks 留空时按本机网段补上。"""
    values = {"host": _check_host(args.host), "port": _check_port(args.port)}
    if args.networks is None:
        networks = current.get("allowed_networks", "")
        if not networks.strip():
            values["allowed_networks"] = auto_networks()
    else:
        values["allowed_networks"] = _check_networks(args.networks)
    return {key: value for key, value in values.items() if value}


def read_current(text):
    """读出 [api] 段现有键值，用来判断要不要补 allowed_networks。"""
    lines = text.splitlines()
    header, end = _section_bounds(lines, SECTION)
    if header is None:
        return {}
    current = {}
    for index in range(header + 1, end):
        key = _key_of(lines[index])
        if key is not None:
            current[key] = lines[index].split("=", 1)[1].strip()
    return current


def rebuild(args, source=None):
    """用示例配置重新生成一份，坏掉的那份先留着。"""
    source = source or args.rebuild_from or EXAMPLE_CONFIG
    if not os.path.exists(source):
        print("找不到示例配置：%s" % source, file=sys.stderr)
        return 2
    if os.path.exists(args.config):
        broken = args.config + ".broken.bak"
        shutil.copy2(args.config, broken)
        print("坏掉的旧文件已备份为 %s" % broken)
    shutil.copy2(source, args.config)
    print("已用 %s 重建 %s" % (source, args.config))
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="把 config.ini 的 [api] 改成本机可达")
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--networks", default=None,
                        help="允许访问的网段，逗号分隔；不给就按本机网段补空值")
    parser.add_argument("--apply", action="store_true", help="真的写文件（默认只看）")
    parser.add_argument("--rebuild", action="store_true",
                        help="当前文件读不了或结构坏了时，用示例配置重建")
    parser.add_argument("--rebuild-from", default=None,
                        help="重建用的示例文件，默认 config/config.example.ini")
    args = parser.parse_args(argv)

    missing = not os.path.exists(args.config)
    if missing and not args.rebuild:
        print("找不到配置文件：%s" % args.config, file=sys.stderr)
        print("加 --rebuild 用示例配置重建一份", file=sys.stderr)
        return 2

    text, encoding = "", "utf-8"
    broken = missing
    if not missing:
        try:
            text, encoding = read_text(args.config)
        except TextDecodeError as exc:
            print("读不了：%s" % exc, file=sys.stderr)
            broken = True

    if not broken:
        try:
            check_structure(text)
        except EditError as exc:
            print("文件结构不对：%s" % exc, file=sys.stderr)
            broken = True

    if broken:
        if not args.rebuild:
            print("加 --rebuild 用 config.example.ini 重建一份（坏的会备份）",
                  file=sys.stderr)
            return 3
        result = rebuild(args)
        if result is not None:
            return result
        text, encoding = read_text(args.config)

    if encoding not in ("utf-8-sig", "utf-8"):
        print("配置文件是 %s 编码（记事本存的 ANSI），按原编码读入" % encoding)

    try:
        values = build_values(args, read_current(text))
        new_text, changes = update_ini(text, values)
        check_structure(new_text)
    except EditError as exc:
        print("改不了：%s" % exc, file=sys.stderr)
        return 2

    if not changes:
        print("[api] 已经是目标配置，没有改动")
        return 0

    for key, old, new in changes:
        print("  %-16s %s -> %s" % (key, old or "(空)", new))

    if not args.apply:
        print("预览模式，没有写文件。加 --apply 才真的改。")
        return 0

    backup = args.config + ".bak"
    shutil.copy2(args.config, backup)
    # 按原编码写回，别把 GBK 文件变成 UTF-8 让记事本打开变乱码
    write_text(args.config, new_text,
               "utf-8" if encoding == "utf-8-sig" else encoding)
    print("已写入 %s（备份 %s，编码 %s）" % (args.config, backup, encoding))
    return 0


if __name__ == "__main__":
    sys.exit(main())
