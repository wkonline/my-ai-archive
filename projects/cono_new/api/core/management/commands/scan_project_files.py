import fcntl
import json
import os

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from api.core import models
from api.core.project_files import root
from api.core.project_files import scan_project_files as scan_files


def _indexed_document_count():
    return models.ProjectDocument.objects.filter(
        is_delete=False, missing=False).count()


def _root_looks_empty(base):
    """共享盘未挂载时目录可能仍存在但为空，先拦截，避免把全部索引标缺失。"""
    try:
        years = [entry for entry in os.scandir(base)
                 if entry.is_dir() and not entry.name.startswith('.')]
    except OSError:
        return True
    for year in years:
        try:
            for entry in os.scandir(year.path):
                if entry.is_dir() and not entry.name.startswith('.'):
                    return False
        except OSError:
            continue
    return True


def _state_path():
    return getattr(
        settings, 'PROJECT_FILE_SCAN_STATE',
        os.path.join(settings.BACKUP_DIR, 'project_scan_state.json'))


def _read_state(path):
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_state(path, data):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


class Command(BaseCommand):
    help = '全量扫描项目资料共享目录并更新索引；默认每天空闲时段执行一次。'

    def add_arguments(self, parser):
        parser.add_argument(
            '--if-due', action='store_true',
            help='只在空闲窗口内且今天还没扫描时执行')
        parser.add_argument(
            '--force', action='store_true', help='忽略时间判断，立即扫描')
        parser.add_argument(
            '--hour', type=int, default=None,
            help='空闲窗口开始小时，默认读取 PROJECT_FILE_SCAN_HOUR')
        parser.add_argument(
            '--window-hours', type=int, default=None,
            help='空闲窗口长度，默认读取 PROJECT_FILE_SCAN_WINDOW_HOURS')
        parser.add_argument(
            '--verbose', action='store_true', help='打印跳过原因')

    def handle(self, *args, **options):
        state_path = _state_path()
        now = timezone.localtime()

        if options['if_due'] and not options['force']:
            hour = options['hour']
            if hour is None:
                hour = getattr(settings, 'PROJECT_FILE_SCAN_HOUR', 2)
            window = options['window_hours']
            if window is None:
                window = getattr(settings, 'PROJECT_FILE_SCAN_WINDOW_HOURS', 4)
            state = _read_state(state_path)
            if state.get('last_run_date') == now.date().isoformat():
                if options['verbose']:
                    self.stdout.write('跳过：今天已扫描过项目资料')
                return
            if not (hour <= now.hour < hour + window):
                if options['verbose']:
                    self.stdout.write(
                        '跳过：当前 {}:00 不在空闲窗口 {:02d}:00-{:02d}:00'.format(
                            now.hour, hour, hour + window))
                return

        os.makedirs(os.path.dirname(state_path) or '.', exist_ok=True)
        lock_path = state_path + '.lock'
        with open(lock_path, 'w', encoding='utf-8') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if options['verbose']:
                    self.stdout.write('跳过：已有项目资料扫描任务在运行')
                return

            if _indexed_document_count() and _root_looks_empty(root()):
                self.stderr.write(
                    '扫描失败：共享目录为空，已跳过，避免把全部项目资料误标为缺失')
                raise SystemExit(1)

            stats, unmatched = scan_files()
            if not stats.get('root_exists'):
                self.stderr.write('扫描失败：项目资料共享目录不可访问')
                raise SystemExit(1)

            _write_state(state_path, {
                'last_run_date': now.date().isoformat(),
                'finished_at': timezone.localtime().isoformat(),
                'stats': stats,
                'unmatched': unmatched,
            })

        self.stdout.write(
            '扫描完成：目录 {}，文件 {}，更新 {}，缺失 {}，未匹配目录 {}'.format(
                stats.get('folders', 0), stats.get('documents', 0),
                stats.get('updated', 0), stats.get('missing', 0),
                len(unmatched)))
