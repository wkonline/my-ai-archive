"""
新版前后端分离 - API 配置
本地开发直接连接真实 MySQL（老版 cono 库），不用 SQLite 测试库。
如需切回 SQLite 测试库，设 USE_SQLITE=1。
"""
import os
import sys
from pathlib import Path
from datetime import timedelta

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# 本项目 core 复用老版 cono 应用（from cono.models import *），
# 而 gunicorn/manage.py 的工作目录是 api/，需要把仓库根目录加入模块搜索路径。
PROJECT_ROOT = BASE_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-$_+6ouqgn0hxgt19h&!1yh@^=@@x4xnzxg!zb=vyeg513kv$(j')
# 老版系统（cono_web）的 SECRET_KEY：老密码哈希 = md5(这个值 + 明文密码)。
# 新版 API 校验老账号必须用同一个盐值，否则线上所有账号都提示“用户名或密码错误”。
LEGACY_SECRET_KEY = os.environ.get(
    'LEGACY_SECRET_KEY',
    'django-insecure-$_+6ouqgn0hxgt19h&!1yh@^=@@x4xnzxg!zb=vyeg513kv$(j',
)
# 账号密码等敏感字段的加密密钥，必须与老系统一致；生产由 compose/db.env 注入。
CONO_SECRET_KEY = os.environ.get('CONO_SECRET_KEY') or LEGACY_SECRET_KEY
DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() == 'true'
# 云端只读站点：拦截所有写接口，操作日志/公告已读/下载计数不落库。
CONO_READ_ONLY = os.environ.get('CONO_READ_ONLY', '') == '1'
ALLOWED_HOSTS = os.environ.get('DJANGO_ALLOWED_HOSTS', '*').split(',')
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]

if not DEBUG:
    if SECRET_KEY.startswith('django-insecure-'):
        raise ImproperlyConfigured(
            '生产环境必须设置 DJANGO_SECRET_KEY，不能使用默认开发密钥')
    if '*' in ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            '生产环境必须设置 DJANGO_ALLOWED_HOSTS，不能使用 *')

if os.environ.get('DJANGO_BEHIND_HTTPS', '') == '1':
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    USE_X_FORWARDED_HOST = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'cono.apps.ConoConfig',   # 老版模型（api.core.models 从这里导入）
    'api.core.apps.CoreConfig',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    # 必须早于 Session/Auth：db.env 切换后，登录和权限查询要立刻走新库。
    'cono.tools.runtime_db.RuntimeDatabaseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # 操作日志放在最后：request.user 由 DRF 在视图里认证时写回底层 HttpRequest，
    # 只有等视图执行完才拿得到，见 api/core/middleware.py
    'api.core.middleware.ReadOnlyMiddleware',
    'api.core.middleware.OperationLogMiddleware',
]

ROOT_URLCONF = 'cono_api.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'cono_api.wsgi.application'

# 本地开发：直接连接真实 MySQL（复用老版 cono 库）
# 设 USE_SQLITE=1 可切回 SQLite 测试库
if os.environ.get('USE_SQLITE', '') == '1':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': os.environ.get('CONO_LOCAL_DB_PATH') or (BASE_DIR / 'db.sqlite3'),
        }
    }
else:
    import pymysql
    pymysql.install_as_MySQLdb()
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('DJANGO_DB_NAME', 'cono'),
            'USER': os.environ.get('DJANGO_DB_USER', 'cono'),
            'PASSWORD': os.environ.get('DJANGO_DB_PASSWORD', 'cono2024'),
            'HOST': os.environ.get('DJANGO_DB_HOST', '192.168.1.201'),
            'PORT': int(os.environ.get('DJANGO_DB_PORT', '3306')),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# 数据库自动备份：每天凌晨 1 点执行，自动备份保留份数。
DB_BACKUP_HOUR = int(os.environ.get('DJANGO_DB_BACKUP_HOUR', '1'))
DB_BACKUP_KEEP = int(os.environ.get('DJANGO_DB_BACKUP_KEEP', '30'))

STATIC_URL = 'static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
MEDIA_URL = '/media/'
# 必须与老版共用同一个 media 目录：老版 BASE_DIR 是仓库根，即 /app/media（NAS 上挂载
# cono_media）。新版 BASE_DIR 是 api/，若用 BASE_DIR/media 会落到 /app/api/media，
# Nginx 的 /media/ alias 指向 cono_media，上传的附件会 404。
MEDIA_ROOT = os.environ.get('DJANGO_MEDIA_ROOT') or os.path.join(PROJECT_ROOT, 'media')
# 生产环境由 Nginx 内部 location 读取媒体文件，Django 只做鉴权后返回
# X-Accel-Redirect，避免大文件经过 Python 进程。本地为空时直接 FileResponse。
MEDIA_X_ACCEL_PREFIX = os.environ.get('CONO_MEDIA_X_ACCEL_PREFIX', '')
# 项目跟踪表共享目录（Synology Drive），另一套程序也在用；新版只读写，不改目录结构。
# 容器里默认挂到 /app/media/project_tracking，可用 CONO_PROJECT_FILES_ROOT 覆盖。
PROJECT_FILES_ROOT = os.environ.get('CONO_PROJECT_FILES_ROOT') or '/volume1/CompanyFiles/项目跟踪表'
# 备份目录同样以仓库根为基准，与老版 cono/tools/db_backup.py 落在同一处。
BACKUP_DIR = os.environ.get('DJANGO_BACKUP_DIR') or os.path.join(PROJECT_ROOT, 'backups')
# 项目资料每天在空闲时段全量扫描一次；默认 02:00 开始，窗口 4 小时。
PROJECT_FILE_SCAN_HOUR = int(os.environ.get('CONO_PROJECT_SCAN_HOUR', '2'))
PROJECT_FILE_SCAN_WINDOW_HOURS = int(
    os.environ.get('CONO_PROJECT_SCAN_WINDOW_HOURS', '4'))
PROJECT_FILE_SCAN_STATE = (
    os.environ.get('CONO_PROJECT_SCAN_STATE')
    or os.path.join(BACKUP_DIR, 'project_scan_state.json'))

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# 老版权限/菜单配置（从 cono_new/settings.py 复制，供权限管理栏目使用）
# 直接引用老项目 settings 文件以保持一致，避免维护两份。
import importlib.util as _ilu
import pathlib as _pl
_old_settings_path = _pl.Path(__file__).resolve().parent.parent.parent / 'cono_new' / 'settings.py'
try:
    _spec = _ilu.spec_from_file_location('_old_cono_settings', _old_settings_path)
    _mod = _ilu.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    CONO_PERMISSION = getattr(_mod, 'CONO_PERMISSION', {})
    CONO_MENU = getattr(_mod, 'CONO_MENU', {})
except Exception as _e:
    CONO_PERMISSION = {}
    CONO_MENU = {}

# JWT 认证
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'api.core.authentication.CoreUserJWTAuthentication',
        'api.core.authentication.ApiKeyAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'EXCEPTION_HANDLER': 'api.core.exceptions.cono_exception_handler',
}

SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=8),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    # 不轮换 refresh token：轮换只有在能拉黑旧 token 时才有安全收益，
    # 而 token_blacklist 应用的 OutstandingToken.user 指向 AUTH_USER_MODEL（auth.User），
    # 本项目认证的是老库 cono.User，装了会直接让登录报 ValueError。
    # 只轮换不拉黑反而有害：每次刷新都会 set_exp() 重置成 7 天，
    # 让"记住登录一天"的用户无限续期。保持关闭，refresh token 到期即失效。
    'ROTATE_REFRESH_TOKENS': False,
    'BLACKLIST_AFTER_ROTATION': False,
}

# CORS（本地 Vite dev 跨域）
CORS_ALLOWED_ORIGINS = [
    'http://localhost:5173',
    'http://127.0.0.1:5173',
]
CORS_ALLOW_CREDENTIALS = True

# 缓存：验证码等跨进程共享数据。
# gunicorn 起多个 worker 时，进程内字典无法共享，会导致“验证码错误”随机出现；
# 这里用文件缓存（同一容器内各 worker 共享 /tmp），无需额外 Redis。
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
        'LOCATION': os.environ.get('DJANGO_CACHE_DIR', '/tmp/cono_django_cache'),
        'TIMEOUT': 300,
    }
}
