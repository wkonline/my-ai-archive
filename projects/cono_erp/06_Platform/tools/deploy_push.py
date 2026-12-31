# -*- coding: utf-8 -*-
"""把 06_Platform 推送到另一台 Windows。

两种传输方式，按系统自动选：

  robocopy  Windows 开发机 → 目标机的管理共享（D$），目标机不用装任何东西
  smb       macOS / Linux  → 目标机的管理共享，mount_smbfs + rsync

配置文件、日志、本地 sqlite、缓存都不推。

Windows：
    python tools\\deploy_push.py --host 192.168.1.158 --path "D$\\cono_erp\\06_Platform" --dry-run

macOS：
    python3 tools/deploy_push.py --host 192.168.1.158 --path "D$/cono_erp/06_Platform" --dry-run

密码只从环境变量读，不要写进命令行。
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import subprocess
import sys
import tempfile

SCRIPT_VERSION = "4"

SOURCE_DEFAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 目标机自己维护、不能被覆盖的：配置、日志、本地库、缓存
EXCLUDE_DIRS = (".git", "__pycache__", ".venv", "venv", "logs", "probe_reports",
                ".pytest_cache")
EXCLUDE_FILES = ("config.ini", "config.local.ini", "env.bat", "*.db", "*.log",
                 "*.pyc", "*.pyo")

ROBOCOPY_OK_MAX = 7

ROBOCOPY_TEXT = {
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

# rsync：0 正常；24 复制过程中源文件被删了（同步场景正常）；23 有文件没传完
RSYNC_OK = (0, 24)
RSYNC_TEXT = {
    0: "已同步",
    23: "有文件没有传完（部分失败）",
    24: "已同步（源端有文件在复制过程中被删掉，正常）",
}


def default_transport():
    return "robocopy" if os.name == "nt" else "smb"


def unc_path(host, remote_path):
    """拼 UNC 路径。host 可以是 192.168.1.50 或主机名。"""
    host = (host or "").strip().strip("\\")
    remote_path = (remote_path or "").strip().strip("\\/")
    if not host or not remote_path:
        raise ValueError("主机和目标路径都不能为空")
    return "\\\\%s\\%s" % (host, remote_path)


def share_root(unc):
    """从 UNC 取出共享根，net use 要连到这一层：\\\\host\\D$"""
    parts = unc.lstrip("\\").split("\\")
    if len(parts) < 2:
        raise ValueError("UNC 路径至少要有主机和共享名：%s" % unc)
    return "\\\\%s\\%s" % (parts[0], parts[1])


def smb_split(remote_path):
    """把 "D$/cono_erp/06_Platform" 拆成 ("D$", "cono_erp/06_Platform")。"""
    parts = [part for part in (remote_path or "").replace("\\", "/").split("/") if part]
    if not parts:
        raise ValueError("目标路径不能为空")
    return parts[0], "/".join(parts[1:])


def robocopy_args(source, dest, mirror=False, dry_run=False, threads=None):
    """robocopy 参数。默认 /E（含子目录，不删目标多余文件）。"""
    if os.path.normcase(os.path.abspath(source)) == os.path.normcase(dest):
        raise ValueError("源和目标不能是同一个目录")
    args = [source, dest, "/E", "/R:2", "/W:2", "/NDL", "/NP"]
    if threads:
        args.append("/MT:%d" % threads)
    if mirror:
        args.append("/MIR")
    if dry_run:
        args.append("/L")
    args.append("/XD")
    args.extend(EXCLUDE_DIRS)
    args.append("/XF")
    args.extend(EXCLUDE_FILES)
    return args


def rsync_args(source, dest, mirror=False, dry_run=False):
    """rsync 参数。-rlt 而不是 -a：SMB 挂载点改不了属主和权限，-a 会报错。"""
    args = ["rsync", "-rlt", "-i", "--human-readable"]
    if mirror:
        args.append("--delete")
    if dry_run:
        args.append("--dry-run")
    for name in EXCLUDE_DIRS:
        args.extend(["--exclude", name + "/"])
    for name in EXCLUDE_FILES:
        args.extend(["--exclude", name])
    # 末尾斜杠：复制目录内容，而不是目录本身
    args.append(os.path.join(source, ""))
    args.append(dest)
    return args


def summarize_rsync(output):
    """数一下 rsync -i 的输出：复制了几个、删了几个。"""
    copied = deleted = 0
    for line in (output or "").splitlines():
        if line.startswith(">f") or line.startswith(">d"):
            copied += 1
        elif line.startswith("*deleting"):
            deleted += 1
    return copied, deleted


def exit_meaning(code):
    """robocopy 的退出码是位掩码：0-7 都算成功，8 以上才是失败。"""
    text = ROBOCOPY_TEXT.get(code)
    if text is None:
        text = ("复制失败，退出码 %d" % code) if code > ROBOCOPY_OK_MAX \
            else ("退出码 %d" % code)
    return code <= ROBOCOPY_OK_MAX, text


def rsync_meaning(code):
    text = RSYNC_TEXT.get(code, "同步失败，退出码 %d" % code)
    return code in RSYNC_OK, text


def net_use_command(share, user, password):
    return ["net", "use", share, password, "/user:%s" % user]


def net_use_delete_command(share):
    return ["net", "use", share, "/delete", "/y"]


def smb_user(user, host):
    """mount_smbfs 的 URL 里已经写了主机，账号不要再带 "主机\\" 前缀。"""
    user = (user or "").strip()
    for prefix in (host + "\\", host + "/", ".\\"):
        if user.lower().startswith(prefix.lower()):
            return user[len(prefix):]
    return user


def mount_command(host, share, user, password, mountpoint):
    url = "//%s:%s@%s/%s" % (smb_user(user, host), password, host, share)
    return ["mount_smbfs", url, mountpoint]


def unmount_command(mountpoint):
    return ["umount", mountpoint]


def resolve_password(args):
    """密码来源：环境变量优先，其次交互式提示。都没有就返回 None。

    提示输入比 set/export 省事：不会留在命令历史，也不会被粘贴的多行命令吃掉。
    """
    password = os.environ.get(args.password_env)
    if password:
        return password
    if not sys.stdin.isatty():
        return None
    try:
        return getpass.getpass("目标机密码（%s，输入时不显示）："
                               % (args.user or args.host or "共享"))
    except (EOFError, KeyboardInterrupt):
        print("")
        return None


def run(command, dry_run=False):
    """执行外部命令，返回 (退出码, 输出)。dry_run 只打印不执行。"""
    if dry_run:
        print("  $ " + " ".join(command))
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


def print_plan(source, dest, mirror, transport):
    print("脚本版本 %s（支持 robocopy 和 smb）" % SCRIPT_VERSION)
    print("源目录   %s" % source)
    print("目标     %s" % dest)
    print("传输     %s" % transport)
    print("模式     %s" % ("镜像（会删除目标多余文件）" if mirror else "增量（不删除）"))
    print("排除     目录 %s" % ", ".join(EXCLUDE_DIRS))
    print("         文件 %s" % ", ".join(EXCLUDE_FILES))
    print("")


def build_parser():
    parser = argparse.ArgumentParser(
        description="把 06_Platform 推送到另一台 Windows（管理共享 + robocopy/rsync）")
    parser.add_argument("--dest", help='目标 UNC，如 "\\\\192.168.1.50\\D$\\cono_erp\\06_Platform"')
    parser.add_argument("--host", help="目标机 IP 或主机名")
    parser.add_argument("--path", help='目标机上的路径，如 "D$\\cono_erp\\06_Platform"')
    parser.add_argument("--source", default=SOURCE_DEFAULT, help="源目录，默认当前项目")
    parser.add_argument("--transport", choices=("auto", "robocopy", "smb"),
                        default="auto", help="传输方式，默认按系统自动选")
    parser.add_argument("--dry-run", action="store_true", help="只列清单，不复制")
    parser.add_argument("--mirror", action="store_true",
                        help="镜像模式，会删掉目标多余文件（需同时给 --yes）")
    parser.add_argument("--yes", action="store_true", help="确认执行危险操作")
    parser.add_argument("--threads", type=int, default=8,
                        help="robocopy 并发线程数，1-128，默认 8")
    parser.add_argument("--user", help="目标机账号，如 192.168.1.50\\\\Administrator")
    parser.add_argument("--password-env", default="CONO_ERP_DEPLOY_PASSWORD",
                        help="存放密码的环境变量名")
    parser.add_argument("--mountpoint",
                        help="已经挂好的共享目录（如 /Volumes/D$），给了就跳过挂载和卸载")
    parser.add_argument("--print-only", action="store_true",
                        help="只打印将执行的命令，不调用任何外部程序")
    return parser


def push_robocopy(args, dest):
    try:
        command = robocopy_args(args.source, dest, mirror=args.mirror,
                                dry_run=args.dry_run, threads=args.threads)
    except ValueError as exc:
        print("参数错误：%s" % exc)
        return 2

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

    password = resolve_password(args) if share else None
    if share and not password:
        print("缺少密码：在终端里跑会提示输入；脚本里跑请设环境变量 %s"
              % args.password_env)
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
        print("找不到 robocopy。macOS / Linux 上用 --transport smb。")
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
    print("代码有改动时，目标机需要重启服务才生效。")
    return 0


def push_smb(args, host, remote_path):
    if not host:
        print("参数错误：--transport smb 需要 --host")
        return 2
    try:
        share, subpath = smb_split(remote_path)
    except ValueError as exc:
        print("参数错误：%s" % exc)
        return 2
    preview = args.print_only or args.dry_run
    if not args.mountpoint and not args.user and not preview:
        print("参数错误：--transport smb 需要 --user（或先挂好共享再用 --mountpoint）")
        return 2

    own_mount = not args.mountpoint
    mountpoint = args.mountpoint or tempfile.mkdtemp(prefix="cono_erp_smb_")
    destination = os.path.join(mountpoint, subpath) if subpath else mountpoint
    command = rsync_args(args.source, destination, mirror=args.mirror,
                         dry_run=args.dry_run)

    if args.print_only:
        if own_mount:
            print("  $ " + " ".join(mount_command(host, share,
                                                  args.user or "<账号>",
                                                  "<密码>", mountpoint)))
        print("  $ " + " ".join(command))
        if own_mount:
            print("  $ " + " ".join(unmount_command(mountpoint)))
        return 0

    # 预览时没给密码就不挂载、也不弹提示，只把命令列出来
    if own_mount and args.dry_run and not os.environ.get(args.password_env):
        print("  $ " + " ".join(mount_command(host, share, args.user or "<账号>",
                                              "<密码>", mountpoint)))
        print("  $ " + " ".join(command))
        print("  $ " + " ".join(unmount_command(mountpoint)))
        print("")
        print("预览模式，没有挂载也没有复制。设好 %s 才能看到文件差异。"
              % args.password_env)
        return 0

    password = resolve_password(args) if own_mount else None
    if own_mount and not password:
        print("缺少密码：在终端里跑会提示输入；脚本里跑请设环境变量 %s"
              % args.password_env)
        return 2

    if shutil.which("rsync") is None:
        print("找不到 rsync。macOS 自带；Linux 上装 rsync 包。")
        return 2

    if own_mount:
        os.makedirs(mountpoint, exist_ok=True)
        print("挂载 //%s/%s 到 %s" % (host, share, mountpoint))
        print("（密码会短暂出现在进程列表里；不想这样，就先用访达连一次共享，"
              "再用 --mountpoint /Volumes/%s）" % share)
        code, output = run(mount_command(host, share, args.user, password, mountpoint))
        if code != 0:
            print("挂载失败（mount_smbfs 退出码 %d）：" % code)
            print(output.strip())
            print("\n常见原因：账号密码错、共享名写错（是 D$ 不是 D:）、"
                  "目标机没开管理共享、防火墙拦了 445。")
            shutil.rmtree(mountpoint, ignore_errors=True)
            return 1

    if not args.dry_run:
        try:
            # rsync 只建最后一层，中间目录不存在会报 code 11
            os.makedirs(destination, exist_ok=True)
        except OSError as exc:
            print("无法创建目标目录 %s：%s" % (destination, exc))
            return 1

    try:
        code, output = run(command, dry_run=args.dry_run)
    except FileNotFoundError:
        print("找不到 rsync。")
        return 2
    finally:
        if own_mount:
            run(unmount_command(mountpoint))
            shutil.rmtree(mountpoint, ignore_errors=True)

    if args.dry_run:
        if output.strip():
            print(output.strip()[-2000:])
        print("预览模式，没有复制任何文件。去掉 --dry-run 才会真推。")
        return 0

    ok, text = rsync_meaning(code)
    copied, deleted = summarize_rsync(output)
    print("")
    if output.strip():
        print(output.strip()[-2000:])
        print("")
    if args.dry_run:
        print("将要复制 %d 个文件" % copied)
    elif copied or deleted:
        print("本次复制 %d 个文件，删除 %d 个" % (copied, deleted))
    else:
        print("没有需要同步的文件（目标已是最新）")
    print("结果：%s" % text)
    if not ok:
        print("提示：文件被占用时先停目标机的服务再推；权限问题看共享是否给了写权限。")
        return 1
    print("代码有改动时，目标机需要重启服务才生效。")
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    transport = default_transport() if args.transport == "auto" else args.transport

    if not os.path.isdir(args.source):
        print("源目录不存在：%s" % args.source)
        return 2
    if not 1 <= args.threads <= 128:
        print("参数错误：--threads 要在 1 到 128 之间")
        return 2

    if transport == "smb":
        host = args.host
        remote_path = args.path
        if args.dest and not host:
            parts = args.dest.strip().lstrip("\\").replace("\\", "/").split("/")
            host = parts[0]
            remote_path = "/".join(parts[1:])
        print_plan(args.source, "//%s/%s" % (host, (remote_path or "").lstrip("/")),
                   args.mirror, "smb（mount_smbfs + rsync）")
        return push_smb(args, host, remote_path)

    try:
        dest = resolve_destination(args)
    except ValueError as exc:
        print("参数错误：%s" % exc)
        return 2

    if args.mirror and not args.yes:
        print("拒绝执行：--mirror 会删除目标机上源端没有的文件，"
              "包括那台机器的 config.ini 和日志。")
        print("确认要镜像的话，加上 --yes。")
        return 2

    print_plan(args.source, dest, args.mirror, "robocopy（管理共享）")
    return push_robocopy(args, dest)


if __name__ == "__main__":
    sys.exit(main())
