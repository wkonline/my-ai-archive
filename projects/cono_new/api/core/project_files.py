"""项目跟踪表共享目录的读写、扫描与索引维护。

共享目录（Synology Drive）是唯一事实来源，另一套程序也在读写同一批文件；
这里只负责把目录/文件同步成数据库索引，并让网站按合同目录上传、改名、删除。
"""
import hashlib
import logging
import os
import re
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Max
from django.utils import timezone

from api.core import models

logger = logging.getLogger(__name__)

ELECTRICAL_FOLDER = '电气图纸及装箱打印资料'
MECHANICAL_FOLDER = '机构图纸'
PACKING_FOLDER = '装箱资料'
# 兼容旧目录名/人工建的目录；顺序只影响短路判断，不影响结果。
ELECTRICAL_FOLDER_NAMES = (
    ELECTRICAL_FOLDER, '电气图纸', '电气图纸及装箱资料', '电气原理图')
MECHANICAL_FOLDER_NAMES = (
    MECHANICAL_FOLDER, '机械图纸', '机械图纸及装箱资料')
MECHANICAL_FOLDER_KEYWORDS = ('机构', '机械')
ELECTRICAL_FOLDER_KEYWORDS = ('电气',)

SYSTEM_FOLDERS = (
    ELECTRICAL_FOLDER,
    MECHANICAL_FOLDER,
    '生产任务单技术说明',
    PACKING_FOLDER,
)
CONTRACT_DIR_RE = re.compile(r'^(?P<seq>\d+)----(?P<number>.+?)----(?P<customer>.+)$')
ORDER_NUMBER_RE = re.compile(r'(?<!\d)(\d{10})(?!\d)')
_INVALID_CHARS_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def root():
    return getattr(settings, 'PROJECT_FILES_ROOT', '') or ''


def apply_shared_permissions(path, is_dir=False):
    """让共享目录所有者能读写 API 新建的文件/目录。

    API 容器以 root 写入 NFS，mkstemp/open 默认会生成 root:root 0600 或 0644，
    Synology Drive 账户读不到、也改不了。这里统一改成 0664/0775，并把属主
    对齐共享根目录，避免同步任务报“账户没有写入权限”。
    """
    try:
        os.chmod(path, 0o775 if is_dir else 0o664)
    except OSError:
        logger.warning('设置共享文件权限失败：%s', path, exc_info=True)
    try:
        owner = os.stat(root())
        if hasattr(os, 'chown'):
            os.chown(path, owner.st_uid, owner.st_gid)
    except OSError:
        logger.debug('设置共享文件属主失败：%s', path, exc_info=True)


def safe_join(relative):
    """把相对路径拼到共享根下，拒绝 ../ 和绝对路径。"""
    root_real = os.path.realpath(root())
    relative = (relative or '').replace('\\', '/').strip('/')
    target = os.path.realpath(os.path.join(root_real, relative))
    if target != root_real and not target.startswith(root_real + os.sep):
        raise ValueError('非法路径')
    return target


def safe_component(name):
    """清理单级目录/文件名，保留中文。"""
    name = (name or '').strip().strip('.')
    name = _INVALID_CHARS_RE.sub('_', name)
    return name[:200] or '未命名'


def contract_sequence(contract):
    """合同目录序号：去掉 order_number 里的年份前缀。

    order_number 从 2024 年起是 2026001 这种格式，但共享目录里只需要
    001、151 这样的年度内序号，否则同一年的文件夹会重复带年份。
    """
    value = contract.order_number or 0
    text = str(value)
    year = getattr(getattr(contract, 'date', None), 'year', None)
    year_text = str(year) if year else ''
    if year_text and text.startswith(year_text) and len(text) > 4:
        text = text[len(year_text):]
    elif len(text) >= 7 and text[:4].isdigit() and 2000 <= int(text[:4]) <= 2099:
        text = text[4:]
    try:
        return int(text)
    except (TypeError, ValueError):
        return 0


def contract_folder(contract):
    year = contract.date.year if getattr(contract, 'date', None) else ''
    return '{year}年度/{seq:03d}----{number}----{customer}'.format(
        year=year,
        seq=contract_sequence(contract),
        number=safe_component(contract.contract_number),
        customer=safe_component(
            contract.customer.company_name if contract.customer else ''),
    )


def _folder_matches_contract(contract, folder_name):
    if _match_contract(folder_name) == contract:
        return True
    number = contract.contract_number or ''
    return bool(number and number in folder_name)


def contract_base(contract):
    """合同在共享目录里的实际主目录。

    优先用精确路径；其次找已索引的“合同 + 年度”主目录；再退回到文件系统里
    按合同号匹配，避免序号/客户名与目录名不一致时上传、建目录被拒。
    """
    computed = contract_folder(contract)
    if models.ProjectFolder.objects.filter(
            contract=contract, relative_path=computed, is_delete=False).exists():
        return computed
    year = os.path.dirname(computed)
    folder = models.ProjectFolder.objects.filter(
        contract=contract, parent_path=year, is_delete=False,
    ).order_by('relative_path').first()
    if folder is not None:
        return folder.relative_path
    year_abs = safe_join(year)
    if os.path.isdir(year_abs):
        for entry in os.scandir(year_abs):
            if entry.is_dir() and _folder_matches_contract(contract, entry.name):
                return '{}/{}'.format(year, entry.name)
    # 合同日期跨年时 computed 年份可能不是实际目录年份，最后再扫一遍年度目录。
    if root() and os.path.isdir(safe_join('')):
        for year_entry in os.scandir(safe_join('')):
            if not (year_entry.is_dir() and year_entry.name.endswith('年度')):
                continue
            for entry in os.scandir(year_entry.path):
                if entry.is_dir() and _folder_matches_contract(
                        contract, entry.name):
                    return '{}/{}'.format(year_entry.name, entry.name)
    return computed


def _order_number_in_folder(abs_path):
    """取电气图纸目录下一级子文件夹名里的 10 位连续数字。"""
    try:
        with os.scandir(abs_path) as entries:
            folders = sorted(
                (entry for entry in entries
                 if entry.is_dir() and not entry.name.startswith('.')),
                key=lambda entry: entry.name)
    except OSError:
        return ''
    for entry in folders:
        match = ORDER_NUMBER_RE.search(entry.name)
        if match:
            return match.group(1)
    return ''


def electrical_order_number(contract):
    """从项目资料的电气图纸目录提取订单号，找不到返回空串。"""
    if contract is None or not root():
        return ''
    try:
        base = safe_join(contract_base(contract))
    except (OSError, ValueError):
        return ''
    if not os.path.isdir(base):
        return ''
    candidates = []
    for name in ELECTRICAL_FOLDER_NAMES:
        path = os.path.join(base, name)
        if os.path.isdir(path):
            candidates.append(path)
    if not candidates:
        try:
            with os.scandir(base) as entries:
                candidates = [
                    entry.path for entry in entries
                    if entry.is_dir() and any(
                        keyword in entry.name
                        for keyword in ELECTRICAL_FOLDER_KEYWORDS)
                ]
        except OSError:
            return ''
    for path in candidates:
        value = _order_number_in_folder(path)
        if value:
            return value
    return ''


def project_order_number(contract):
    """项目订单号：优先读电气图纸子文件夹，缺失时回退合同顺序号。"""
    if contract is None:
        return ''
    return electrical_order_number(contract) or str(contract.order_number or '')


def _contract_folder_target(contract, actual):
    """保留实际目录的合同号/客户部分，只把序号换成不带年份的序号。"""
    parent, name = (actual.rsplit('/', 1) if '/' in actual else ('', actual))
    match = re.match(r'^(?P<seq>\d+)----(?P<rest>.+)$', name)
    if not match:
        return actual
    expected = '{:03d}'.format(contract_sequence(contract))
    if match.group('seq') == expected:
        return actual
    new_name = '{}----{}'.format(expected, match.group('rest'))
    return '{}/{}'.format(parent, new_name) if parent else new_name


def _folder_sequence(relative):
    match = re.match(r'^(?P<seq>\d+)----', os.path.basename(relative))
    return match.group('seq') if match else ''


def _contract_folder_candidates(contract, computed):
    """找出同一合同在年度目录下的所有主目录（可能同时存在新旧两个）。"""
    years = {os.path.dirname(computed)}
    try:
        actual = contract_base(contract)
        years.add(os.path.dirname(actual))
    except (OSError, ValueError):
        pass
    candidates = []
    for year in sorted(y for y in years if y):
        try:
            year_abs = safe_join(year)
        except ValueError:
            continue
        if not os.path.isdir(year_abs):
            continue
        for entry in os.scandir(year_abs):
            if not entry.is_dir():
                continue
            relative = '{}/{}'.format(year, entry.name)
            if (relative == computed
                    or _folder_matches_contract(contract, entry.name)):
                if _folder_sequence(entry.name):
                    candidates.append(relative)
    return candidates


def _merge_folder_tree(source, target):
    """把 source 目录内容合并进 target；同名文件保留两份，不覆盖。"""
    source_abs = safe_join(source)
    target_abs = safe_join(target)
    os.makedirs(target_abs, exist_ok=True)
    for entry in list(os.scandir(source_abs)):
        destination = os.path.join(target_abs, entry.name)
        if not os.path.exists(destination):
            os.rename(entry.path, destination)
        elif entry.is_dir() and os.path.isdir(destination):
            _merge_folder_tree(
                '{}/{}'.format(source, entry.name),
                '{}/{}'.format(target, entry.name))
        else:
            safe_name = _unique_name(target_abs, entry.name)
            os.rename(entry.path, os.path.join(target_abs, safe_name))
    try:
        os.rmdir(source_abs)
    except OSError:
        logger.warning('旧合同目录未能完全清空：%s', source, exc_info=True)


def _mark_index_deleted(relative):
    models.ProjectFolder.objects.filter(relative_path=relative).update(
        is_delete=True)
    models.ProjectFolder.objects.filter(
        relative_path__startswith=relative + '/').update(is_delete=True)
    models.ProjectDocument.objects.filter(
        relative_path__startswith=relative + '/').update(is_delete=True)


def _move_index_paths(contract, old, new, new_name):
    for folder in models.ProjectFolder.objects.filter(relative_path=old):
        folder.relative_path = new
        folder.name = new_name
        folder.parent_path = os.path.dirname(new)
        folder.save(update_fields=['relative_path', 'name', 'parent_path'])
    for folder in models.ProjectFolder.objects.filter(
            relative_path__startswith=old + '/'):
        folder.relative_path = new + folder.relative_path[len(old):]
        folder.parent_path = os.path.dirname(folder.relative_path)
        folder.save(update_fields=['relative_path', 'parent_path'])
    for doc in models.ProjectDocument.objects.filter(
            relative_path__startswith=old + '/'):
        doc.relative_path = new + doc.relative_path[len(old):]
        doc.save(update_fields=['relative_path'])


def migrate_contract_folder(contract):
    """把历史“年份+序号”合同目录改成纯序号目录，并合并重复目录。

    项目资料“检测”会在建目录前调用这里。只改序号；目标已存在时把旧目录
    内容合并进去，同名文件保留两份，避免丢文件。
    """
    if contract is None:
        return None
    if not root():
        return contract_base(contract)
    computed = contract_folder(contract)
    expected = '{:03d}'.format(contract_sequence(contract))
    candidates = _contract_folder_candidates(contract, computed)
    expected_candidates = [
        path for path in candidates
        if _folder_sequence(path) == expected
    ]
    target = expected_candidates[0] if expected_candidates else computed
    legacy = [
        path for path in candidates
        if path != target and _folder_sequence(path) != expected
    ]
    if not legacy:
        return target

    # 没有现成的目标目录时，把第一个旧目录改名为目标，再把其余旧目录合并进来。
    if not os.path.exists(safe_join(target)):
        first = legacy.pop(0)
        target = _contract_folder_target(contract, first)
        try:
            os.rename(safe_join(first), safe_join(target))
            try:
                with transaction.atomic():
                    _move_index_paths(contract, first, target, os.path.basename(target))
            except Exception:
                os.rename(safe_join(target), safe_join(first))
                raise
            apply_shared_permissions(safe_join(target), is_dir=True)
        except Exception:
            logger.warning('迁移合同目录失败：%s -> %s', first, target, exc_info=True)
            return first

    for source in legacy:
        if source == target or not os.path.isdir(safe_join(source)):
            continue
        try:
            _merge_folder_tree(source, target)
            _mark_index_deleted(source)
        except Exception:
            logger.warning('合并合同目录失败：%s -> %s', source, target, exc_info=True)
    apply_shared_permissions(safe_join(target), is_dir=True)
    return target


def ensure_contract_folder(contract, user=None):
    """建合同主目录 + 4 个固定子目录，并同步索引。幂等。"""
    if contract is None:
        return None
    relative = migrate_contract_folder(contract)
    main_abs = safe_join(relative)
    os.makedirs(main_abs, exist_ok=True)
    apply_shared_permissions(main_abs, is_dir=True)
    main, _ = models.ProjectFolder.objects.update_or_create(
        relative_path=relative,
        defaults={
            'contract': contract,
            'name': os.path.basename(relative),
            'parent_path': os.path.dirname(relative),
            'is_system': True,
            'created_by': user,
            'is_delete': False,
        })
    for name in SYSTEM_FOLDERS:
        child = '{}/{}'.format(relative, name)
        child_abs = safe_join(child)
        os.makedirs(child_abs, exist_ok=True)
        apply_shared_permissions(child_abs, is_dir=True)
        models.ProjectFolder.objects.update_or_create(
            relative_path=child,
            defaults={
                'contract': contract,
                'name': name,
                'parent_path': relative,
                'is_system': True,
                'created_by': user,
                'is_delete': False,
            })
    return main


def _countable_file(filename):
    """忽略目录同步工具产生的隐藏文件/临时文件。"""
    name = (filename or '').strip()
    if not name or name.startswith('.') or name.startswith('~$'):
        return False
    return name.lower() not in ('thumbs.db', 'desktop.ini')


def _document_folder_info(contract, relative):
    value = models.ProjectDocument.objects.filter(
        contract=contract, is_delete=False, missing=False,
        relative_path__startswith=relative + '/',
    ).aggregate(latest=Max('mtime'), count=Count('id'))
    return bool(value['count']), value['latest']


def _verified_folder_info(contract, relative):
    """索引有记录时，至少确认一个文件仍在共享目录里。

    不能只看索引：外部删除文件后索引可能尚未重新扫描，直接把旧记录当成
    “已上传”会让缺图纸项目漏检。确认过再返回，可避免每次递归遍历整个目录。
    """
    value = models.ProjectDocument.objects.filter(
        contract=contract, is_delete=False, missing=False,
        relative_path__startswith=relative + '/',
    ).aggregate(latest=Max('mtime'), count=Count('id'))
    if not value['count']:
        return None
    for doc in models.ProjectDocument.objects.filter(
            contract=contract, is_delete=False, missing=False,
            relative_path__startswith=relative + '/',
    ).only('relative_path').order_by('-mtime')[:10]:
        try:
            if os.path.isfile(safe_join(doc.relative_path)):
                return True, value['latest']
        except (OSError, ValueError):
            continue
    return None


def _folder_info(contract, folder_name):
    """返回 (目录内是否有文件, 最新文件修改时间)。"""
    if contract is None:
        return False, None
    base = contract_base(contract)
    relative = '{}/{}'.format(base, folder_name)
    if root():
        try:
            abs_path = safe_join(relative)
        except ValueError:
            abs_path = ''
        if abs_path and os.path.isdir(abs_path):
            indexed = _verified_folder_info(contract, relative)
            if indexed is not None:
                return indexed
            latest = None
            for dirpath, _dirnames, filenames in os.walk(abs_path):
                for name in filenames:
                    if not _countable_file(name):
                        continue
                    try:
                        mtime = os.path.getmtime(os.path.join(dirpath, name))
                    except OSError:
                        continue
                    value = timezone.make_aware(datetime.fromtimestamp(mtime))
                    if latest is None or value > latest:
                        latest = value
            return latest is not None, latest
        # 根目录可访问但合同目录不存在时，索引里的旧记录不能当作“已上传”。
        if os.path.isdir(root()):
            return False, None
    return _document_folder_info(contract, relative)


def _keyword_folder_info(contract, keywords):
    """固定目录名不存在时，按关键字找实际图纸目录。"""
    if contract is None:
        return False, None
    try:
        base_abs = safe_join(contract_base(contract))
    except ValueError:
        return False, None
    if not os.path.isdir(base_abs):
        return False, None
    has_files = False
    latest = None
    for entry in os.scandir(base_abs):
        if not entry.is_dir():
            continue
        if not any(keyword in entry.name for keyword in keywords):
            continue
        found, value = _folder_info(contract, entry.name)
        has_files = has_files or found
        if value is not None and (latest is None or value > latest):
            latest = value
    return has_files, latest


def _normalize_folder_names(folder_names):
    if isinstance(folder_names, str):
        return (folder_names,)
    return tuple(folder_names)


def folder_files_info(contract, folder_names, keywords=()):
    """合并多个候选目录：任意一个有文件即 has_files，并取最新修改时间。"""
    has_files = False
    latest = None
    for folder_name in _normalize_folder_names(folder_names):
        found, value = _folder_info(contract, folder_name)
        has_files = has_files or found
        if value is not None and (latest is None or value > latest):
            latest = value
    if not has_files and keywords:
        found, value = _keyword_folder_info(contract, keywords)
        has_files = found
        if value is not None and (latest is None or value > latest):
            latest = value
    return has_files, latest


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def _mtime(path):
    return datetime.fromtimestamp(
        os.path.getmtime(path), tz=timezone.get_current_timezone())


def _match_contract(folder_name):
    m = CONTRACT_DIR_RE.match(folder_name)
    if not m:
        return None
    # 合同号唯一；序号/客户名只用于展示，客户改名后仍按合同号匹配
    return models.Contract.objects.filter(
        contract_number=m.group('number'), is_delete=False).first()


def _folder_is_system(rel_dir, contract):
    base = contract_folder(contract)
    return rel_dir == base or (
        os.path.dirname(rel_dir) == base
        and os.path.basename(rel_dir) in SYSTEM_FOLDERS)


def index_generated_file(contract, relative_path, user=None):
    """把程序生成的文件登记到项目资料索引，页面无需再等一次全盘扫描。"""
    abs_path = safe_join(relative_path)
    stat = os.stat(abs_path)
    rel_dir = os.path.dirname(relative_path)
    folder = _upsert_folder(rel_dir, contract, user) if rel_dir else None
    doc, _ = models.ProjectDocument.objects.update_or_create(
        relative_path=relative_path,
        defaults={
            'contract': contract,
            'folder': folder,
            'filename': os.path.basename(relative_path),
            'size': stat.st_size,
            'mtime': _mtime(abs_path),
            'sha256': _file_sha256(abs_path),
            'source': 'web',
            'uploaded_by': user,
            'missing': False,
            'is_delete': False,
        })
    return doc


def _upsert_folder(rel_dir, contract, user=None):
    folder, _ = models.ProjectFolder.objects.update_or_create(
        relative_path=rel_dir,
        defaults={
            'contract': contract,
            'name': os.path.basename(rel_dir),
            'parent_path': os.path.dirname(rel_dir),
            'is_system': bool(contract and _folder_is_system(rel_dir, contract)),
            'is_delete': False,
        })
    return folder


def scan_project_files(contract=None):
    """扫描共享目录，更新目录/文件索引；返回统计和未匹配目录。"""
    base = safe_join('')
    stats = {'folders': 0, 'documents': 0, 'updated': 0, 'missing': 0,
             'folders_missing': 0, 'unmatched': 0,
             'root_exists': os.path.isdir(base)}
    unmatched = []
    if not stats['root_exists']:
        logger.warning('共享目录不存在：%s', base)
        return stats, unmatched

    seen_docs = set()
    seen_folders = set()
    seen_contract_ids = set()
    for dirpath, _dirnames, filenames in os.walk(base):
        rel_dir = os.path.relpath(dirpath, base).replace(os.sep, '/')
        if rel_dir == '.':
            rel_dir = ''
        parts = rel_dir.split('/') if rel_dir else []
        if len(parts) < 2:
            continue
        contract_obj = _match_contract(parts[1])
        if contract is not None and contract_obj != contract:
            continue
        if contract_obj is None:
            if len(parts) == 2:
                stats['unmatched'] += 1
                if parts[1] not in unmatched:
                    unmatched.append(parts[1])
            continue
        folder = _upsert_folder(rel_dir, contract_obj)
        seen_folders.add(rel_dir)
        seen_contract_ids.add(contract_obj.pk)
        stats['folders'] += 1
        for filename in filenames:
            abs_file = os.path.join(dirpath, filename)
            if not os.path.isfile(abs_file):
                continue
            rel_file = '{}/{}'.format(rel_dir, filename)
            seen_docs.add(rel_file)
            stats['documents'] += 1
            size = os.path.getsize(abs_file)
            mtime = _mtime(abs_file)
            doc = models.ProjectDocument.objects.filter(
                relative_path=rel_file).first()
            if (doc and doc.size == size and doc.mtime
                    and int(doc.mtime.timestamp()) == int(mtime.timestamp())
                    and not doc.missing):
                continue
            defaults = {
                'contract': contract_obj,
                'folder': folder,
                'filename': filename,
                'size': size,
                'mtime': mtime,
                'sha256': _file_sha256(abs_file),
                'missing': False,
                'is_delete': False,
            }
            if doc is None:
                defaults['source'] = 'scan'
            models.ProjectDocument.objects.update_or_create(
                relative_path=rel_file, defaults=defaults)
            stats['updated'] += 1

    qs = models.ProjectDocument.objects.filter(is_delete=False, missing=False)
    if contract is not None:
        qs = qs.filter(contract=contract)
    for doc in qs:
        if doc.relative_path not in seen_docs:
            doc.missing = True
            doc.save(update_fields=['missing'])
            stats['missing'] += 1

    # 只对本次检测的合同清理旧目录索引，避免把其它合同/手工目录误删。
    if contract is not None and contract.pk in seen_contract_ids:
        stale_folders = models.ProjectFolder.objects.filter(
            contract=contract, is_delete=False,
        ).exclude(relative_path__in=seen_folders)
        for folder in stale_folders:
            models.ProjectDocument.objects.filter(
                relative_path__startswith=folder.relative_path + '/',
            ).update(is_delete=True)
            folder.is_delete = True
            folder.save(update_fields=['is_delete'])
            stats['folders_missing'] += 1
    return stats, unmatched


def _unique_name(folder_abs, filename):
    stem, ext = os.path.splitext(filename)
    stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    candidate = '{}_{}{}'.format(stem, stamp, ext)
    counter = 1
    while os.path.exists(os.path.join(folder_abs, candidate)):
        candidate = '{}_{}_{}{}'.format(stem, stamp, counter, ext)
        counter += 1
    return candidate


def upload_file(contract, folder_relative, upload, overwrite=False, user=None):
    base = contract_base(contract)
    relative_folder = (folder_relative or base).replace('\\', '/').strip('/')
    if not (relative_folder == base or relative_folder.startswith(base + '/')):
        raise ValueError('目录不属于该合同')
    folder_abs = safe_join(relative_folder)
    os.makedirs(folder_abs, exist_ok=True)
    apply_shared_permissions(folder_abs, is_dir=True)
    filename = safe_component(os.path.basename(upload.name or 'file'))
    if os.path.exists(os.path.join(folder_abs, filename)) and not overwrite:
        filename = _unique_name(folder_abs, filename)
    target = os.path.join(folder_abs, filename)
    with open(target, 'wb') as f:
        for chunk in upload.chunks():
            f.write(chunk)
    apply_shared_permissions(target)
    rel_file = '{}/{}'.format(relative_folder, filename)
    folder = models.ProjectFolder.objects.filter(
        relative_path=relative_folder).first()
    doc, _ = models.ProjectDocument.objects.update_or_create(
        relative_path=rel_file,
        defaults={
            'contract': contract,
            'folder': folder,
            'filename': filename,
            'size': os.path.getsize(target),
            'mtime': _mtime(target),
            'sha256': _file_sha256(target),
            'source': 'web',
            'uploaded_by': user,
            'missing': False,
            'is_delete': False,
        })
    return doc


def create_folder(contract, parent_relative, name, user=None):
    base = contract_base(contract)
    parent_relative = (parent_relative or base).replace('\\', '/').strip('/')
    if not (parent_relative == base or parent_relative.startswith(base + '/')):
        raise ValueError('目录不属于该合同')
    name = safe_component(name)
    relative = '{}/{}'.format(parent_relative, name)
    target_abs = safe_join(relative)
    os.makedirs(target_abs, exist_ok=True)
    apply_shared_permissions(target_abs, is_dir=True)
    folder, _ = models.ProjectFolder.objects.update_or_create(
        relative_path=relative,
        defaults={
            'contract': contract,
            'name': name,
            'parent_path': parent_relative,
            'is_system': False,
            'created_by': user,
            'is_delete': False,
        })
    return folder


def rename_path(obj, new_name, user=None):
    if isinstance(obj, models.ProjectFolder) and obj.is_system:
        raise ValueError('系统目录不允许重命名')
    new_name = safe_component(new_name)
    old_relative = obj.relative_path
    parent = os.path.dirname(old_relative)
    new_relative = '{}/{}'.format(parent, new_name) if parent else new_name
    old_abs = safe_join(old_relative)
    new_abs = safe_join(new_relative)
    if os.path.exists(new_abs):
        raise ValueError('目标名称已存在')
    os.rename(old_abs, new_abs)

    if isinstance(obj, models.ProjectFolder):
        for child in models.ProjectFolder.objects.filter(
                relative_path__startswith=old_relative + '/'):
            child.relative_path = new_relative + child.relative_path[len(old_relative):]
            child.parent_path = os.path.dirname(child.relative_path)
            child.save(update_fields=['relative_path', 'parent_path'])
        for doc in models.ProjectDocument.objects.filter(
                relative_path__startswith=old_relative + '/'):
            doc.relative_path = new_relative + doc.relative_path[len(old_relative):]
            doc.save(update_fields=['relative_path'])
        obj.relative_path = new_relative
        obj.name = new_name
        obj.parent_path = parent
        obj.save(update_fields=['relative_path', 'name', 'parent_path'])
    else:
        obj.relative_path = new_relative
        obj.filename = new_name
        obj.save(update_fields=['relative_path', 'filename'])
    return obj


def delete_path(obj):
    abs_path = safe_join(obj.relative_path)
    if isinstance(obj, models.ProjectFolder):
        if obj.is_system:
            raise ValueError('系统目录不允许删除')
        if os.path.isdir(abs_path) and os.listdir(abs_path):
            raise ValueError('目录非空，请先清空')
        if os.path.isdir(abs_path):
            os.rmdir(abs_path)
        models.ProjectDocument.objects.filter(
            relative_path__startswith=obj.relative_path + '/').update(is_delete=True)
    else:
        if os.path.isfile(abs_path):
            os.remove(abs_path)
    obj.is_delete = True
    obj.save(update_fields=['is_delete'])
    return obj


def folder_tree(contract):
    folders = list(models.ProjectFolder.objects.filter(
        contract=contract, is_delete=False).order_by('relative_path'))
    counts = {
        row['folder_id']: row['total']
        for row in models.ProjectDocument.objects.filter(
            contract=contract, is_delete=False, missing=False
        ).values('folder_id').annotate(total=Count('id'))
    }
    totals = {f.relative_path: counts.get(f.id, 0) for f in folders}
    for f in sorted(folders, key=lambda x: x.relative_path.count('/'),
                    reverse=True):
        if f.parent_path in totals:
            totals[f.parent_path] += totals[f.relative_path]
    nodes = {
        f.relative_path: {
            'id': f.id,
            'name': f.name,
            'relative_path': f.relative_path,
            'parent_path': f.parent_path,
            'is_system': f.is_system,
            'file_count': totals.get(f.relative_path, 0),
            'children': [],
        } for f in folders
    }
    roots = []
    for f in folders:
        node = nodes[f.relative_path]
        parent = nodes.get(f.parent_path)
        if parent is not None:
            parent['children'].append(node)
        else:
            roots.append(node)
    return roots


def document_queryset(contract=None, folder=None, keyword=None):
    qs = models.ProjectDocument.objects.filter(is_delete=False)
    if contract is not None:
        qs = qs.filter(contract=contract)
    if folder:
        qs = qs.filter(folder__relative_path=folder)
    if keyword:
        qs = qs.filter(filename__icontains=keyword)
    return qs.order_by('filename')
