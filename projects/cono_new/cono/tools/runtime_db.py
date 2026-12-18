"""运行中的默认数据库切换。

`deploy/db.env` 是主备库的唯一配置来源。新版 API 和老版 cono_web 都挂载同一个
仓库目录，因此每次请求开始时读取该文件并比较连接参数，变化后关闭本线程旧连接、
替换 Django 的 default 配置。这样故障切换不需要重启容器，也不会只切换到一个
gunicorn worker。
"""
import logging
import os
import threading

from django.conf import settings
from django.db import connections

logger = logging.getLogger(__name__)

_LOCK = threading.RLock()
_TLS = threading.local()


def db_env_path():
    root = getattr(settings, 'PROJECT_ROOT', None) or getattr(settings, 'BASE_DIR', None)
    return os.environ.get('CONO_DB_ENV_FILE') or os.path.join(str(root), 'deploy', 'db.env')


def read_db_env(path=None):
    path = path or db_env_path()
    values = {}
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, value = line.split('=', 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        return {}
    return values


def _desired_db(env):
    return {
        'NAME': env.get('DB_NAME', 'cono'),
        'USER': env.get('DB_USER', 'cono'),
        'PASSWORD': env.get('DB_PASSWORD', 'cono2024'),
        'HOST': env.get('DB_HOST', '192.168.1.201'),
        'PORT': int(env.get('DB_PORT', '3306')),
    }


def _close_default():
    try:
        connections['default'].close()
    except Exception:
        pass
    # ConnectionHandler 把连接缓存在线程本地对象上；close() 只断开，不删除对象，
    # 不删除的话下一次 connections['default'] 仍会拿到旧 settings 的连接。
    try:
        if hasattr(connections._connections, 'default'):
            delattr(connections._connections, 'default')
    except Exception:
        pass


def apply_runtime_db(force=False):
    """按 db.env 切换当前进程/线程的 default 连接。

    返回 True 表示连接参数发生了变化。读取失败、SQLite 环境或配置不完整时
    保持原连接不变，避免把本地开发环境误切到生产库。
    """
    path = db_env_path()
    try:
        stat = os.stat(path)
    except OSError:
        return False
    signature = (stat.st_mtime_ns, stat.st_size)
    if not force and getattr(_TLS, 'signature', None) == signature:
        return False

    env = read_db_env(path)
    if not env.get('DB_HOST'):
        _TLS.signature = signature
        return False

    current = connections.databases.get('default') or {}
    if current.get('ENGINE') != 'django.db.backends.mysql':
        _TLS.signature = signature
        return False

    desired = _desired_db(env)
    with _LOCK:
        changed = any(str(current.get(key)) != str(value) for key, value in desired.items())
        if changed:
            _close_default()
            current.update(desired)
            try:
                settings.DATABASES['default'].update(desired)
            except Exception:
                pass
            logger.warning(
                'database connection switched to %s:%s/%s',
                desired['HOST'], desired['PORT'], desired['NAME'])
        else:
            # 其他 worker 可能已经改过全局配置；本线程仍可能缓存着旧连接。
            _close_default()
        _TLS.signature = signature
    return changed


def update_db_env(updates, path=None):
    """原子更新 db.env，保留注释和其他配置项。"""
    path = path or db_env_path()
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            lines = fh.read().splitlines()
    except OSError:
        lines = []

    seen = set()
    out = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('#') and '=' in stripped:
            key = stripped.split('=', 1)[0].strip()
            if key in updates:
                out.append('{}={}'.format(key, updates[key]))
                seen.add(key)
                continue
        out.append(line)

    for key, value in updates.items():
        if key not in seen:
            out.append('{}={}'.format(key, value))

    # 容器以 root 运行，直接 replace 会把文件变成 root:root 600，NAS 上的
    # cono 用户就读不到 db.env，sync.sh 会误判为没有远端配置。保留原属主和权限。
    owner = None
    try:
        st = os.stat(path)
        owner = (st.st_uid, st.st_gid, st.st_mode & 0o777)
    except OSError:
        pass

    tmp = '{}.tmp.{}'.format(path, os.getpid())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(out).rstrip() + '\n')
        if owner:
            try:
                os.chown(tmp, owner[0], owner[1])
                os.chmod(tmp, owner[2] or 0o600)
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


class RuntimeDatabaseMiddleware:
    """在每个请求进入业务视图前应用 db.env。"""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            apply_runtime_db()
        except Exception:
            logger.exception('failed to apply runtime database config')
        return self.get_response(request)
