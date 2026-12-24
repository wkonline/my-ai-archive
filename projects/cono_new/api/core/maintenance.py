"""系统维护模式：除超级管理员外，认证通过后统一返回 503。"""
from rest_framework.exceptions import APIException

MAINTENANCE_MESSAGE = '系统更新维护中，开发者将在完成更新后尽快恢复服务'


class MaintenanceMode(APIException):
    status_code = 503
    default_detail = MAINTENANCE_MESSAGE
    default_code = 'maintenance'


def is_maintenance_enabled():
    try:
        from api.core.models import SystemSetting
        return bool(SystemSetting.load().maintenance_mode)
    except Exception:
        # 配置表未迁移或数据库异常时不影响正常登录，避免把系统锁死。
        return False


def is_super_admin(user):
    role = getattr(user, 'api_role', None) or getattr(user, 'role', '')
    return role == 'admin'


def enforce_maintenance(user):
    if user is not None and not is_super_admin(user) \
            and is_maintenance_enabled():
        raise MaintenanceMode()
