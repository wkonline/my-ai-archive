"""数据库备份/还原 API（新版程序）—— 独立注册，不依赖 router.

恢复操作改为异步后台执行，HTTP 立即返回任务状态，
通过 /api/backup/restore/status/ 查询进度。

这些视图不经过 DRF 的权限体系，因此每个入口都要显式校验登录与权限码，
否则任何人都能下载/覆盖整个数据库。
"""
import datetime
import json
import os
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path

from django.core.cache import cache
from django.db import connections

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from django.conf import settings

from api.core.permissions import effective_role, get_effective_permissions
from cono.tools.runtime_db import apply_runtime_db, read_db_env, update_db_env

# 备份文件名只允许这些字符，杜绝 ../ 与绝对路径穿越
_SAFE_NAME_RE = re.compile(r'^[A-Za-z0-9_.-]+\.sql$')


def _auth_error(request, permission_code):
    """校验登录状态与权限码，通过返回 None，否则返回 JsonResponse。"""
    from api.core.authentication import ApiKeyAuthentication, CoreUserJWTAuthentication
    from rest_framework.exceptions import AuthenticationFailed

    try:
        auth = CoreUserJWTAuthentication().authenticate(request)
    except AuthenticationFailed:
        auth = None
    if auth is None:
        try:
            auth = ApiKeyAuthentication().authenticate(request)
        except AuthenticationFailed:
            auth = None
    if not auth:
        return JsonResponse({'detail': '身份认证信息未提供。'}, status=401)
    request.user, _ = auth
    if effective_role(request.user) == 'admin':
        return None
    perms = get_effective_permissions(request.user)
    if perms is None or permission_code in perms:
        return None
    return JsonResponse({'detail': '无权访问'}, status=403)


def _backup_file(name):
    """把文件名解析为备份目录内的文件；非法名或越界返回 None。"""
    name = (name or '').strip()
    if not _SAFE_NAME_RE.match(name):
        return None
    return _backup_dir() / name


def _redact(text, extra_secret=None):
    """把 stderr 里的数据库密码替换成 ******，避免随接口返回或落日志。"""
    if not text:
        return text
    for secret in (_db_config()['password'], extra_secret):
        if secret:
            text = text.replace(secret, '******')
    return text


def _db_config():
    """当前生效的数据库连接，而不是进程启动时的环境变量。"""
    try:
        config = connections['default'].settings_dict
    except Exception:
        config = {}
    return {
        'user': config.get('USER') or os.environ.get('DJANGO_DB_USER', 'cono'),
        'password': config.get('PASSWORD') or os.environ.get('DJANGO_DB_PASSWORD', 'cono2024'),
        'name': config.get('NAME') or os.environ.get('DJANGO_DB_NAME', 'cono'),
        'host': config.get('HOST') or os.environ.get('DJANGO_DB_HOST', '192.168.1.201'),
        'port': str(config.get('PORT') or os.environ.get('DJANGO_DB_PORT', '3306')),
    }


def _can_switch(user):
    if effective_role(user) == 'admin':
        return True
    perms = get_effective_permissions(user)
    return perms is None or 'systemsetting_edit' in perms


def _backup_items():
    d = _backup_dir()
    files = sorted(d.glob('*.sql'), key=os.path.getmtime, reverse=True)
    items = []
    for f in files:
        st = f.stat()
        items.append({
            'name': f.name,
            'size': f'{st.st_size / 1024:.1f} KB',
            'size_bytes': st.st_size,
            'created': datetime.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
        })
    return items


def _latest_backup():
    files = sorted(_backup_dir().glob('*.sql'), key=os.path.getmtime, reverse=True)
    return files[0] if files else None


def _test_mysql(host, port, user, password, name, timeout=5):
    import pymysql
    conn = pymysql.connect(
        host=host, port=int(port), user=user, password=password,
        database=name, connect_timeout=timeout, read_timeout=timeout,
        write_timeout=timeout, charset='utf8mb4',
    )
    try:
        with conn.cursor() as cur:
            cur.execute('SELECT 1')
            cur.fetchone()
            cur.execute('SELECT @@read_only, @@super_read_only')
            row = cur.fetchone()
        return {'read_only': int(row[0]), 'super_read_only': int(row[1])}
    finally:
        conn.close()


def _mysql_error_detail(exc, label, user, db_name):
    args = getattr(exc, 'args', ()) or ()
    if args and args[0] == 1045:
        if label == 'NAS 数据库':
            return (
                f'{label}拒绝应用账号 {user}：请先在 NAS 上创建同名账号，'
                f'密码与 deploy/db.env 一致，并授予 {db_name} 库权限'
                '（见 deploy/README.md「首次配置 NAS 从库」）。'
            )
        if label == '原主库 201':
            return f'{label}拒绝应用账号 {user}：请确认 201 上的 cono 账号和密码仍然有效。'
        return f'{label}拒绝应用账号 {user}：请检查 DB_USER / DB_PASSWORD 是否正确。'
    return _redact(str(exc))


def _no_ssl_args(client):
    """MariaDB 客户端默认校验服务端证书，连自签证书的 MySQL 会报 TLS 错误，需关闭 SSL。
    两种客户端参数不同：MariaDB 只认 --skip-ssl，Oracle MySQL 只认 --ssl-mode=DISABLED。"""
    try:
        r = subprocess.run([client, '--version'], capture_output=True, timeout=10)
        version = (r.stdout or b'').decode('utf-8', 'replace').lower()
    except (OSError, subprocess.SubprocessError):
        version = ''
    if 'mariadb' in version:
        return ['--skip-ssl']
    return ['--ssl-mode=DISABLED']


def _mysql_bin():
    return os.environ.get('DJANGO_MYSQL_BIN', '/usr/bin/mysql')


def _mysqldump_bin():
    return os.environ.get('DJANGO_MYSQLDUMP_BIN', '/usr/bin/mysqldump')


# 还原任务状态存缓存而非进程内 dict：gunicorn 多 worker 下轮询请求可能打到
# 另一个进程，进程内 dict 会永远查不到任务。缓存是文件后端，跨 worker 共享。
RESTORE_JOB_TTL = 3600


def _set_job(job_id, payload):
    cache.set('restore_job:%s' % job_id, payload, RESTORE_JOB_TTL)


def _get_job(job_id):
    return cache.get('restore_job:%s' % job_id)


def _run_restore_job(job_id, name):
    """后台执行数据库还原，结果写入缓存，供 /backup/restore/status/ 查询。"""
    _set_job(job_id, {'status': 'running', 'detail': ''})
    backup_file = _backup_dir() / name
    c = _db_config()
    cmd = [
        _mysql_bin(),
        *_no_ssl_args(_mysql_bin()),
        '-u', c['user'],
        '-h', c['host'], '-P', str(c['port']), c['name'],
    ]
    try:
        with open(backup_file, 'rb') as fh:
            r = subprocess.run(cmd, stdin=fh, capture_output=True, timeout=900,
                               env={**os.environ, 'MYSQL_PWD': c['password']})
        if r.returncode != 0:
            err = _redact((r.stderr or b'').decode(errors='replace').strip())
            _set_job(job_id, {'status': 'error', 'detail': err or 'mysql 导入失败'})
            return
        _set_job(job_id, {'status': 'success', 'detail': f'已从 {name} 恢复数据库成功'})
    except Exception as e:
        _set_job(job_id, {'status': 'error', 'detail': _redact(str(e))})


def _backup_dir():
    d = Path(getattr(settings, 'BACKUP_DIR', None) or os.environ.get('DJANGO_BACKUP_DIR', '/app/backups'))
    d.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(str(d), 0o755)
    except OSError:
        pass
    return d


@csrf_exempt
def backup_list(request):
    denied = _auth_error(request, 'backup_database')
    if denied:
        return denied
    return JsonResponse(_backup_items(), safe=False)


@csrf_exempt
def database_info(request):
    denied = _auth_error(request, 'backup_database')
    if denied:
        return denied
    env = read_db_env()
    current = _db_config()
    nas_host = env.get('DB_NAS_HOST') or env.get('DB_STANDBY_HOST', '192.168.1.202')
    nas_port = env.get('DB_NAS_PORT') or env.get('DB_STANDBY_PORT', '3307')
    primary_host = env.get('DB_PRIMARY_HOST') or '192.168.1.201'
    primary_port = env.get('DB_PRIMARY_PORT') or '3306'
    standby_host = env.get('DB_STANDBY_HOST', nas_host)
    standby_port = env.get('DB_STANDBY_PORT', nas_port)
    latest = _latest_backup()
    latest_item = None
    if latest:
        st = latest.stat()
        latest_item = {
            'name': latest.name,
            'size': f'{st.st_size / 1024:.1f} KB',
            'created': datetime.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M:%S'),
        }
    return JsonResponse({
        'current': {
            'host': current['host'], 'port': current['port'],
            'name': current['name'], 'user': current['user'],
        },
        'nas': {
            'host': nas_host, 'port': nas_port,
            'read_only': env.get('DB_READ_ONLY', 'ON').upper() == 'ON',
        },
        'primary': {'host': primary_host, 'port': primary_port},
        'standby': {'host': standby_host, 'port': standby_port},
        'configured_host': env.get('DB_HOST', current['host']),
        'configured_port': env.get('DB_PORT', current['port']),
        'backup_count': len(_backup_items()),
        'latest_backup': latest_item,
        'can_switch': _can_switch(request.user),
        'is_on_standby': str(current['host']) == str(nas_host)
                         and str(current['port']) == str(nas_port),
        'is_on_primary': str(current['host']) == str(primary_host)
                         and str(current['port']) == str(primary_port),
    })


@csrf_exempt
def database_test(request):
    denied = _auth_error(request, 'backup_database')
    if denied:
        return denied
    try:
        data = json.loads(request.body) if request.body else {}
    except Exception:
        data = {}
    target = (data.get('target') or 'current').strip()
    env = read_db_env()
    if target in ('standby', 'nas'):
        host = env.get('DB_NAS_HOST') or env.get('DB_STANDBY_HOST', '192.168.1.202')
        port = env.get('DB_NAS_PORT') or env.get('DB_STANDBY_PORT', '3307')
    elif target == 'primary':
        host = env.get('DB_PRIMARY_HOST') or '192.168.1.201'
        port = env.get('DB_PRIMARY_PORT') or '3306'
    else:
        host = env.get('DB_HOST', '192.168.1.201')
        port = env.get('DB_PORT', '3306')
    user = env.get('DB_USER', 'cono')
    password = env.get('DB_PASSWORD', 'cono2024')
    name = env.get('DB_NAME', 'cono')
    try:
        info = _test_mysql(host, port, user, password, name)
        return JsonResponse({'ok': True, 'target': target, 'host': host, 'port': port, **info})
    except Exception as exc:
        if target in ('standby', 'nas'):
            label = 'NAS 数据库'
        elif target == 'primary':
            label = '原主库 201'
        else:
            label = '当前数据库'
        return JsonResponse({
            'ok': False, 'target': target, 'host': host, 'port': port,
            'detail': _mysql_error_detail(exc, label, user, name),
        }, status=502)


def _switch_to_nas(env, current, nas_host, nas_port, primary_host, primary_port,
                   root_password, force):
    """把 NAS 从库提升为可写主库，并把应用切到 NAS。"""
    if str(current['host']) == str(nas_host) and str(current['port']) == str(nas_port):
        return JsonResponse({'detail': '当前已经连接 NAS 数据库'}, status=409)

    import pymysql
    from pymysql.cursors import DictCursor
    conn = pymysql.connect(
        host=nas_host, port=int(nas_port), user='root',
        password=root_password, connect_timeout=5,
        read_timeout=15, write_timeout=15, charset='utf8mb4',
        autocommit=True, cursorclass=DictCursor,
    )
    try:
        # 先确认应用账号能连上从库；账号缺失时不要先停止复制、打开写入。
        try:
            _test_mysql(
                nas_host, nas_port,
                env.get('DB_USER', 'cono'), env.get('DB_PASSWORD', 'cono2024'),
                env.get('DB_NAME', 'cono'),
            )
        except Exception as exc:
            return JsonResponse({
                'detail': _mysql_error_detail(
                    exc, 'NAS 数据库', env.get('DB_USER', 'cono'), env.get('DB_NAME', 'cono'),
                ),
            }, status=409)

        with conn.cursor() as cur:
            cur.execute('SHOW REPLICA STATUS')
            status = cur.fetchone()
            if not status and not force:
                return JsonResponse({
                    'detail': 'NAS 尚未配置复制；如果已经恢复备份，可勾选强制切换',
                }, status=409)
            if status:
                sql_thread = status.get('Replica_SQL_Running')
                lag = status.get('Seconds_Behind_Source')
                if not force:
                    if sql_thread != 'Yes':
                        return JsonResponse({
                            'detail': '从库 SQL 线程未运行；确认数据完整后可勾选强制切换',
                        }, status=409)
                    if lag not in (0, '0', None, 'NULL'):
                        return JsonResponse({
                            'detail': f'从库延迟 {lag} 秒，等追平后再切换',
                        }, status=409)
                cur.execute('STOP REPLICA')
                cur.execute('RESET REPLICA ALL')
            for sql in (
                'SET GLOBAL super_read_only=OFF',
                'SET GLOBAL read_only=OFF',
            ):
                cur.execute(sql)
            cur.execute('SELECT @@read_only AS r, @@super_read_only AS sr')
            flags = cur.fetchone()
    finally:
        conn.close()

    if int(flags['r']) != 0 or int(flags['sr']) != 0:
        return JsonResponse({'detail': 'NAS 数据库仍处于只读状态，切换未完成'}, status=500)

    _test_mysql(
        nas_host, nas_port,
        env.get('DB_USER', 'cono'), env.get('DB_PASSWORD', 'cono2024'),
        env.get('DB_NAME', 'cono'),
    )
    update_db_env({
        'DB_HOST': nas_host,
        'DB_PORT': nas_port,
        'DB_READ_ONLY': 'OFF',
        'DB_SUPER_READ_ONLY': 'OFF',
        'DB_STANDBY_HOST': current['host'],
        'DB_STANDBY_PORT': current['port'],
        'DB_NAS_HOST': nas_host,
        'DB_NAS_PORT': nas_port,
        'DB_PRIMARY_HOST': primary_host,
        'DB_PRIMARY_PORT': primary_port,
    })
    apply_runtime_db(force=True)
    return JsonResponse({
        'message': f'已切换到 NAS 数据库 {nas_host}:{nas_port}',
        'current': {'host': nas_host, 'port': nas_port},
    })


def _switch_to_primary(env, current, nas_host, nas_port, primary_host, primary_port,
                       root_password):
    """切回原 201 主库，并把 NAS 设回只读。"""
    if str(current['host']) == str(primary_host) and str(current['port']) == str(primary_port):
        return JsonResponse({'detail': '当前已经连接原主库 201'}, status=409)

    try:
        info = _test_mysql(
            primary_host, primary_port,
            env.get('DB_USER', 'cono'), env.get('DB_PASSWORD', 'cono2024'),
            env.get('DB_NAME', 'cono'),
        )
    except Exception as exc:
        return JsonResponse({
            'detail': _mysql_error_detail(
                exc, '原主库 201', env.get('DB_USER', 'cono'), env.get('DB_NAME', 'cono'),
            ),
        }, status=409)
    if int(info.get('read_only', 0)) or int(info.get('super_read_only', 0)):
        return JsonResponse({'detail': '原主库 201 当前处于只读状态，不能切回'}, status=409)

    import pymysql
    conn = pymysql.connect(
        host=nas_host, port=int(nas_port), user='root',
        password=root_password, connect_timeout=5,
        read_timeout=15, write_timeout=15, charset='utf8mb4',
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            cur.execute('SET GLOBAL read_only=ON')
            cur.execute('SET GLOBAL super_read_only=ON')
    finally:
        conn.close()

    update_db_env({
        'DB_HOST': primary_host,
        'DB_PORT': primary_port,
        'DB_READ_ONLY': 'ON',
        'DB_SUPER_READ_ONLY': 'ON',
        'DB_STANDBY_HOST': nas_host,
        'DB_STANDBY_PORT': nas_port,
        'DB_NAS_HOST': nas_host,
        'DB_NAS_PORT': nas_port,
        'DB_PRIMARY_HOST': primary_host,
        'DB_PRIMARY_PORT': primary_port,
    })
    apply_runtime_db(force=True)
    return JsonResponse({
        'message': f'已切回原主库 {primary_host}:{primary_port}，请恢复最近备份补齐数据',
        'current': {'host': primary_host, 'port': primary_port},
    })


@csrf_exempt
def database_switch(request):
    """切换当前应用连接：NAS 从库提升，或切回原 201 主库。"""
    denied = _auth_error(request, 'systemsetting_edit')
    if denied:
        return denied
    try:
        data = json.loads(request.body) if request.body else {}
    except Exception:
        data = {}
    target = (data.get('target') or 'standby').strip()
    if target not in ('standby', 'nas', 'primary'):
        return JsonResponse({'detail': '只支持切换到 NAS 或原主库 201'}, status=400)
    root_password = data.get('root_password') or ''
    if not root_password:
        return JsonResponse({'detail': '请提供 NAS MySQL root 密码'}, status=400)
    force = bool(data.get('force'))

    env = read_db_env()
    current = _db_config()
    nas_host = env.get('DB_NAS_HOST') or env.get('DB_STANDBY_HOST', '192.168.1.202')
    nas_port = str(env.get('DB_NAS_PORT') or env.get('DB_STANDBY_PORT', '3307'))
    primary_host = env.get('DB_PRIMARY_HOST') or '192.168.1.201'
    primary_port = str(env.get('DB_PRIMARY_PORT') or '3306')

    import pymysql
    try:
        if target in ('standby', 'nas'):
            return _switch_to_nas(
                env, current, nas_host, nas_port, primary_host, primary_port,
                root_password, force,
            )
        return _switch_to_primary(
            env, current, nas_host, nas_port, primary_host, primary_port,
            root_password,
        )
    except pymysql.MySQLError as exc:
        return JsonResponse({'detail': _redact(str(exc), root_password)}, status=502)
    except Exception as exc:
        return JsonResponse({'detail': _redact(str(exc), root_password)}, status=500)


@csrf_exempt
def backup_create(request):
    denied = _auth_error(request, 'backup_database')
    if denied:
        return denied
    c = _db_config()
    cmd = [
        _mysqldump_bin(), '--no-tablespaces',
        *_no_ssl_args(_mysqldump_bin()),
        '-u', c['user'],
        '-h', c['host'], '-P', c['port'], c['name'],
    ]
    stamp = datetime.datetime.now().strftime('%Y%m%d%H%M%S')
    out = _backup_dir() / f'cono_{stamp}.sql'
    try:
        with open(out, 'wb') as fh:
            r = subprocess.run(cmd, stdout=fh, stderr=subprocess.PIPE, timeout=300,
                               env={**os.environ, 'MYSQL_PWD': c['password']})
        if r.returncode != 0 or out.stat().st_size == 0:
            err = _redact((r.stderr or b'').decode(errors='replace').strip())
            if out.exists():
                out.unlink()
            return JsonResponse({'detail': err or 'mysqldump 失败'}, status=500)
        try:
            os.chown(str(out), 33, 33)
        except OSError:
            pass
        return JsonResponse({'message': '备份成功', 'name': out.name,
                             'size': f'{out.stat().st_size / 1024:.1f} KB'})
    except FileNotFoundError:
        return JsonResponse({'detail': 'mysqldump 未找到，请安装 default-mysql-client'}, status=500)
    except subprocess.TimeoutExpired:
        if out.exists():
            out.unlink()
        return JsonResponse({'detail': '备份超时（超过 5 分钟）'}, status=504)


def _start_restore(name):
    job_id = uuid.uuid4().hex
    t = threading.Thread(target=_run_restore_job, args=(job_id, name), daemon=True)
    t.start()
    return job_id


@csrf_exempt
def backup_restore(request):
    """从指定的 .sql 文件恢复数据库（异步执行，立即返回 job_id）。"""
    denied = _auth_error(request, 'restore_database')
    if denied:
        return denied
    name = ''
    try:
        data = json.loads(request.body) if request.body else {}
        name = data.get('name', '').strip()
    except Exception:
        pass
    if not name:
        return JsonResponse({'detail': '请提供备份文件名'}, status=400)
    backup_file = _backup_file(name)
    if backup_file is None or not backup_file.exists():
        return JsonResponse({'detail': f'备份文件不存在：{name}'}, status=404)
    return JsonResponse({'job_id': _start_restore(name), 'message': '恢复任务已启动'})


@csrf_exempt
def backup_restore_latest(request):
    """恢复备份目录中最新的一份备份。"""
    denied = _auth_error(request, 'restore_database')
    if denied:
        return denied
    latest = _latest_backup()
    if latest is None:
        return JsonResponse({'detail': '备份目录里没有 .sql 备份文件'}, status=404)
    return JsonResponse({
        'job_id': _start_restore(latest.name),
        'name': latest.name,
        'message': f'正在恢复最新备份 {latest.name}',
    })


@csrf_exempt
def backup_restore_status(request):
    """查询恢复任务状态：running / success / error。"""
    denied = _auth_error(request, 'restore_database')
    if denied:
        return denied
    job_id = request.GET.get('job_id', '').strip()
    if not job_id:
        return JsonResponse({'detail': '请提供 job_id'}, status=400)
    job = _get_job(job_id)
    if not job:
        return JsonResponse({'status': 'running', 'detail': '任务尚未开始'})
    return JsonResponse(job)

@csrf_exempt
def backup_delete(request):
    denied = _auth_error(request, 'backup_database')
    if denied:
        return denied
    try:
        data = json.loads(request.body) if request.body else {}
        name = data.get('name', '').strip()
    except Exception:
        name = ''
    if not name:
        return JsonResponse({'detail': '请提供备份文件名'}, status=400)
    backup_file = _backup_file(name)
    if backup_file is None or not backup_file.exists():
        return JsonResponse({'detail': f'备份文件不存在：{name}'}, status=404)
    backup_file.unlink()
    return JsonResponse({'message': f'已删除 {name}'})
