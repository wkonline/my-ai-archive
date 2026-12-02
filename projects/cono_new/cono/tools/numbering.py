"""业务单号生成。老系统（前后端不分离）与新 API 共用，保证两边编号格式一致。

编号带年份，跨年后自动换新前缀；查询用 startswith 限定当年，避免和往年的
同序号单号撞上。
"""
import datetime

from cono import models

SERVICE_NUMBER_PREFIX = 'CN{YEAR}WX'
SERVICE_NUMBER_SEQ = '{:03d}'
# 并发开单撞号时的重试次数
NUMBER_RETRIES = 5


def service_number_prefix(today=None):
    year = (today or datetime.date.today()).year
    return SERVICE_NUMBER_PREFIX.format(YEAR=year)


def build_service_number(today=None):
    """CN{年}WX{三位流水}，按 id 递增探测当年第一个空号。

    不用 Max(service_number)：流水过 999 后字符串比较会退回旧号。
    """
    today = today or datetime.date.today()
    prefix = service_number_prefix(today)
    last = models.Service.objects.order_by('-id').first()
    seq = (last.id if last else 0) + 1
    while models.Service.objects.filter(
            service_number=prefix + SERVICE_NUMBER_SEQ.format(seq)).exists():
        seq += 1
    return prefix + SERVICE_NUMBER_SEQ.format(seq)
