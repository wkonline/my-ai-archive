# -*- coding: utf-8 -*-
"""把 06_Platform 推送到另一台 Windows 机器。

用 Windows 自带的管理共享（D$ / C$）+ robocopy，目标机不需要装任何东西，
也不需要开 SSH。配置文件、日志、本地 sqlite、缓存都不推。

用法（在 06_Platform 目录下执行）：

    :: 先看会做什么，不实际写文件
    python tools\\deploy_push.py --host 192.168.1.50 --path "D$\\cono_erp\\06_Platform" --dry-run

    :: 确认无误后真推
    python tools\\deploy_push.py --host 192.168.1.50 --path "D$\\cono_erp\\06_Platform"

    :: 目标机账号跟当前登录账号不同时，密码放环境变量，不要写进命令行
    set CONO_ERP_DEPLOY_USER=192.168.1.50\\Administrator
    set CONO_ERP_DEPLOY_PASSWORD=目标机密码
    python tools\\deploy_push.py --host 192.168.1.50 --path "D$\\cono_erp\\06_Platform"
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

SOURCE_DEFAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 目标机自己维护，不能被覆盖的：配置、日志、本地库、缓存
EXCLUDE_DIRS = (".git", "__pycache__", ".venv", "venv", "logs", "probe_reports",
                ".pytest_cache")
EXCLUDE_FILES = ("config.ini", "config.local.ini", "*.db", "*.log", "*.pyc",
                 "*.pyo")

ROBOCOPY_OK_MAX = 7

EXIT_TEXT = {
    0: "没有需要复制的文件（目标已是最新）",
    1: "已复制文件",
    2: "目标有多余的文件或目录（本次未删除）",
    3: "已复制文件，且目标有多余文件（本次未删除）",
    4: "目标有文件需要重新复制",
    5: "已复制文件，且目标有文件需要重新复制",
    6: "目标有多余文件，且有文件需要重新复制",
    7: "已复制文件，目标有多余文件，且有文件需要重新复制",
    8: "有文件复制失败（可能被占用），重试或先停服务",
    16: "致命错误：robocopy 无法继续，检查路径和权限",
}


def unc_path(host, remote_path):
    """拼 UNC 路径。host 可以是 192.168.1.50 或主机名。"""
    host = (host or "").strip().strip("\\")
    remote_path = (remote_path or "").strip().strip("\\")
    if not host or not remote_path:
        raise ValueError("主机和目标路径都不能为空")
    return "\\\\%s\\%s" % (host, remote_path)


def share_root(unc):
    """从 UNC 取出共享根，net use 要连到这一层：\\\\host\\D$"""
    parts = unc.lstrip("\\").split("\\")
    if len(parts) < 2:
        raise ValueError("UNC 路径至少要有主机和共享名：%s" % unc)
    return "\\\\%s\\%s" % (parts[0], parts[1])


def robocopy_args(source, dest, mirror=False, dry_run=False, threads=None):
    """robocopy 参数。默认 /E（含子目录，不删目标多余文件）。"""
    if os.path.normcase(os.path.abspath(source)) == os.path.normcase(dest):
        raise ValueError("源和目标不能是同一个目录")
    args = [source, dest, "/E", "/R:2", "/W:2", "/NFL", "/NDL", "/NP"]
    if threads:
        args.append("/MT:%d" % threads)
    if mirror:
        args.append("/MIR")
    if dry_run:
        args.append("/L")
    if EXCLUDE_DIRS:
        args.append("/XD")
        args.extend(EXCLUDE_DIRS)
    if EXCLUDE_FILES:
        args.append("/XF")
        args.extend(EXCLUDE_FILES)
    return args


def exit_meaning(code):
    """robocopy 的退出码是位掩码：0-7 都算成功，8 以上才是失败。"""
    text = EXIT_TEXT.get(code)
    if text is None:
        if code > ROBOCOPY_OK_MAX:
            text = "复制失败，退出码 %d" % code
        else:
            text = "退出码 %d" % code
    return code <= ROBOCOPY_OK_MAX, text


def net_use_command(share, user, password):
    return ["net", "use", share, password, "/user:%s" % user]


def net_use_delete_command(share):
    return ["net", "use", share, "/delete", "/y"]


def run(command, dry_run=False):
    """执行外部命令，返回 (退出码, 输出)。dry_run 只打印不执行。"""
    printable = " ".join(command)
    if dry_run:
        print("  $ " + printable)
        return 0, ""
    completed = subprocess.run(command, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True,
                               errors="replace")
    return completed.returncode, completed.stdout or ""


def resolve_destination(args):
    if args.dest:
        return args.dest.strip()
    if not args.host or not args.path:
        raise ValueError("要么给 --dest，要么同时给 --host 和 --path")
    return unc_path(args.host, args.path)


def build_parser():
    parser = argparse.ArgumentParser(
        description="把 06_Platform 推送到另一台 Windows（robocopy + 管理共享）")
    parser.add_argument("--dest", help='目标 UNC，如 "\\\\192.168.1.50\\D$\\cono_erp\\06_Platform"')
    parser.add_argument("--host", help="目标机 IP 或主机名")
    parser.add_argument("--path", help='目标机上的路径，如 "D$\\cono_erp\\06_Platform"')
    parser.add_argument("--source", default=SOURCE_DEFAULT, help="源目录，默认当前项目")
    parser.add_argument("--dry-run", action="store_true", help="只列清单，不复制")
    parser.add_argument("--mirror", action="store_true",
                        help="镜像模式，会删掉目标多余文件（需同时给 --yes）")
    parser.add_argument("--yes", action="store_true", help="确认执行危险操作")
    parser.add_argument("--threads", type=int, default=8,
                        help="并发线程数，1-128，默认 8")
    parser.add_argument("--user", help="目标机账号，如 192.168.1.50\\\\Administrator")
    parser.add_argument("--password-env", default="CONO_ERP_DEPLOY_PASSWORD",
                        help="存放密码的环境变量名")
    parser.add_argument("--print-only", action="store_true",
                        help="只打印将执行的命令，不调用 robocopy")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)

    try:
        dest = resolve_destination(args)
        command = robocopy_args(args.source, dest, mirror=args.mirror,
                                dry_run=args.dry_run, threads=args.threads)
    except ValueError as exc:
        print("参数错误：%s" % exc)
        return 2

    if not os.path.isdir(args.source):
        print("源目录不存在：%s" % args.source)
        return 2
    if not 1 <= args.threads <= 128:
        print("参数错误：--threads 要在 1 到 128 之间")
        return 2

    if args.mirror and not args.yes:
        print("拒绝执行：--mirror 会删除目标机上源端没有的文件，"
              "包括那台机器的 config.ini 和日志。")
        print("确认要镜像的话，加上 --yes。")
        return 2

    print("源目录   %s" % args.source)
    print("目标     %s" % dest)
    print("模式     %s" % ("镜像（会删除目标多余文件）" if args.mirror else "增量（不删除）"))
    print("排除     目录 %s" % ", ".join(EXCLUDE_DIRS))
    print("         文件 %s" % ", ".join(EXCLUDE_FILES))
    print("")

    share = None
    if args.user:
        try:
            share = share_root(dest)
        except ValueError as exc:
            print("参数错误：%s" % exc)
            return 2

    if args.print_only:
        if share:
            print("  $ " + " ".join(net_use_command(share, args.user, "<密码>")))
        print("  $ " + " ".join(["robocopy"] + command))
        if share:
            print("  $ " + " ".join(net_use_delete_command(share)))
        return 0

    password = os.environ.get(args.password_env)
    if share and not password:
        print("缺少密码：请先设置环境变量 %s（不要把密码写在命令行里，"
              "会留在命令历史）" % args.password_env)
        return 2

    if share:
        code, output = run(net_use_command(share, args.user, password),
                           dry_run=args.dry_run)
        if code != 0 and not args.dry_run:
            print("连接目标机失败（net use 退出码 %d）：" % code)
            print(output.strip())
            print("\n常见原因：账号密码错、目标机没开管理共享、防火墙拦了 445 端口。")
            return 1

    try:
        code, output = run(["robocopy"] + command, dry_run=args.dry_run)
    except FileNotFoundError:
        print("找不到 robocopy。这个脚本只能在 Windows 上跑。")
        return 2
    finally:
        if share:
            run(net_use_delete_command(share), dry_run=args.dry_run)

    if args.dry_run:
        print("预览模式，没有复制任何文件。去掉 --dry-run 才会真推。")
        return 0

    ok, text = exit_meaning(code)
    print("")
    print(output.strip()[-2000:] if output.strip() else "(robocopy 无输出)")
    print("")
    print("结果：%s" % text)
    if not ok:
        print("提示：如果提示文件被占用，先在目标机停掉服务（Ctrl+C 或停 Windows 服务）再推。")
        return 1

    print("下一步：目标机若首次部署，复制 config\\config.example.ini 为 config\\config.ini，"
          "设好环境变量，跑一次 python manage.py init-db。")
    print("代码有改动时，目标机需要重启服务才生效。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
