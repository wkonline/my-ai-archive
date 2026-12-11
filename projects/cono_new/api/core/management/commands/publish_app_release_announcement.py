"""发布/更新「科诺 App 最新版本下载」置顶公告。

安装包来自仓库 projects/cono_new/{windows,android,ios}/build；部署脚本会把整仓
同步到 NAS 的 /app，因此 cono_api 容器里能直接读到这些文件。

命令是原地更新：公告已存在时只刷新标题/正文/发布人，并用最新安装包替换附件，
不会重复创建。正文里的版本、大小、外网地址、SHA256 全部由实际文件生成，
新增安装包后直接再跑一次即可。

    python manage.py publish_app_release_announcement
    python manage.py publish_app_release_announcement --notes "1. 修复..."
    python manage.py publish_app_release_announcement --publisher admin
"""
import hashlib
import re
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from api.core import models

TITLE = '科诺 App 最新版本下载（Windows / Android / iOS）'
LEGACY_TITLE_PREFIX = '科诺 App '
LEGACY_TITLE_SUFFIX = '发布：Windows / Android / iOS 下载'
GITHUB_REPO = 'wkonline/my-ai-archive'

PLATFORMS = (
    {
        'key': 'windows',
        'label': 'Windows',
        'dir': 'windows/build',
        'pattern': 'ConoAftersales-Setup-*.exe',
        'release': 'windows-v{version}',
        'install': '双击 Setup 安装；如提示缺少 WebView2，请先安装微软 WebView2 Runtime。',
    },
    {
        'key': 'android',
        'label': 'Android',
        'dir': 'android/build',
        'pattern': 'ConoAftersales-*-build*.apk',
        'release': 'android-v{version}',
        'install': '允许“安装未知来源应用”后安装 APK。',
    },
    {
        'key': 'ios',
        'label': 'iOS',
        'dir': 'ios/build',
        'pattern': 'ConoAftersales-*-build*.ipa',
        'release': 'ios-native-v{short_version}-build{build}',
        'install': 'IPA 未签名，请使用 AltStore、Sideloadly 等工具自签后安装。',
    },
)

DEFAULT_NOTES = """- 产品管理图片：Web 编辑页缩略图修复；列表图片列显示首图 + 「查看」，弹窗内左右切换多张
- iOS：产品详情页「删除这条记录」上方新增产品图片上传；点击缩略图全屏放大，多张左右滑动
- 产品图片支持 JPG/PNG/WEBP/GIF/BMP/TIFF/HEIC/AVIF，单张 ≤20MB，后端统一转 JPEG/PNG
- iOS 修复关闭相册/相机后误报「网络连接失败，已取消」
- 业务 / 生产 / 售后顶栏公告铃铛：未读红点、60 秒轮询、进详情自动已读、全部已读
- 新增合同：产品名称支持搜索；选中产品名称后自动加载对应产品型号
- 应收应付：开票未付款 / 未开票未付款改为 Tab 切换
- 用户管理列表分页修复，不再只显示 15 条"""

VERSION_RE = re.compile(r'(\d+\.\d+\.\d+)')
BUILD_RE = re.compile(r'build(\d+)', re.IGNORECASE)


class Command(BaseCommand):
    help = '发布/更新「科诺 App 最新版本下载」置顶公告（自动读取最新安装包）'

    def add_arguments(self, parser):
        parser.add_argument('--notes', default='',
                            help='覆盖「本次更新」内容，换行可用 \\n')
        parser.add_argument('--publisher', default='admin',
                            help='发布人用户名，默认 admin')
        parser.add_argument('--force', action='store_true',
                            help='兼容旧用法；现在总是原地更新')

    def handle(self, *args, **options):
        publisher = self._publisher(options['publisher'])
        artifacts = [self._artifact(platform) for platform in PLATFORMS]
        version_text = self._overall_version(artifacts)
        notes = (options['notes'] or DEFAULT_NOTES).replace('\\n', '\n')
        content = self._content(artifacts, version_text, notes)

        with transaction.atomic():
            announcement, duplicates = self._find_existing()
            for duplicate in duplicates:
                self.stdout.write('  删除重复公告 #{} {}'.format(duplicate.id, duplicate.title))
                for att in duplicate.attachments.all():
                    att.file.delete(save=False)
                    att.delete()
                duplicate.delete()

            created = announcement is None
            if created:
                announcement = models.Announcement(
                    title=TITLE, content=content, kind=1,
                    is_top=True, is_active=True, publisher=publisher)
                announcement.save()

            content_changed = (not created) and announcement.content != content
            need_replace = (created
                            or content_changed
                            or self._attachment_names(announcement) != self._new_names(artifacts))
            changed = (created
                       or content_changed
                       or announcement.title != TITLE
                       or announcement.publisher_id != publisher.id
                       or not announcement.is_top
                       or not announcement.is_active
                       or need_replace)

            if not created:
                announcement.title = TITLE
                announcement.content = content
                announcement.kind = 1
                announcement.is_top = True
                announcement.is_active = True
                announcement.publisher = publisher
                if changed:
                    announcement.publish_time = timezone.now()
                announcement.save()

            if need_replace:
                self._replace_attachments(announcement, artifacts)

            if changed:
                announcement.reads.all().delete()
                self.stdout.write('  内容有变化，已清空已读记录，所有用户重新看到未读红点')

            self.stdout.write(self.style.SUCCESS(
                '公告已{}：{}（{} 个附件，发布人 {}）'.format(
                    '创建' if created else '更新',
                    announcement.title,
                    announcement.attachments.count(),
                    publisher.username)))

    def _publisher(self, username):
        username = (username or 'admin').strip() or 'admin'
        user = models.User.objects.filter(username=username).first()
        if user is None:
            user = models.User.objects.filter(role='admin').order_by('id').first()
        if user is None:
            user = models.User.objects.order_by('id').first()
        if user is None:
            raise CommandError('数据库里没有用户，无法确定公告发布人')
        if user.username != username:
            self.stdout.write(self.style.WARNING(
                '找不到用户 {}，改用 {}'.format(username, user.username)))
        return user

    def _find_existing(self):
        matches = list(models.Announcement.objects.filter(title=TITLE).order_by('-id'))
        matches += list(models.Announcement.objects.filter(
            title__startswith=LEGACY_TITLE_PREFIX,
            title__endswith=LEGACY_TITLE_SUFFIX,
        ).order_by('-id'))
        seen, unique = set(), []
        for announcement in matches:
            if announcement.id not in seen:
                seen.add(announcement.id)
                unique.append(announcement)
        if not unique:
            return None, []
        return unique[0], unique[1:]

    def _artifact(self, platform):
        directory = self._project_dir() / platform['dir']
        if not directory.is_dir():
            raise CommandError('找不到安装包目录：{}'.format(directory))
        candidates = []
        for path in directory.glob(platform['pattern']):
            if not path.is_file():
                continue
            candidates.append((
                self._version_tuple(path.name),
                self._build_number(path.name),
                path.stat().st_mtime,
                path,
            ))
        if not candidates:
            raise CommandError('找不到安装包：{} / {}'.format(directory, platform['pattern']))
        candidates.sort(key=lambda item: (item[0], item[1], item[2]))
        version, build, _, path = candidates[-1]
        version_text = '.'.join(str(part) for part in version)
        size = path.stat().st_size
        return {
            'key': platform['key'],
            'label': platform['label'],
            'path': path,
            'version': version,
            'version_text': version_text,
            'build': build,
            'sha256': self._sha256(path),
            'size_text': self._human_size(size),
            'install': platform['install'],
            'release_tag': self._release_tag(platform, version_text, build),
        }

    @staticmethod
    def _overall_version(artifacts):
        version = max((item['version'] for item in artifacts), default=(0, 0, 0))
        return '.'.join(str(part) for part in version)

    def _content(self, artifacts, version_text, notes):
        lines = [
            '科诺 App {} 正式发布，Windows、Android、iOS 三端安装包已放到下方附件。'.format(version_text),
            '',
            '版本信息',
        ]
        for item in artifacts:
            lines.append('- {}：{}'.format(item['label'], self._version_info(item)))
        lines += ['', '下载地址（外网）']
        for item in artifacts:
            lines.append('- {}：{}'.format(item['label'], self._external_url(item)))
        lines += ['', '内网下载', '- 直接点击下方附件，速度更快，不依赖外网。', '', '安装说明']
        for item in artifacts:
            lines.append('- {}：{}'.format(item['label'], item['install']))
        lines += ['', 'SHA256 校验']
        for item in artifacts:
            lines.append('- {}：{}'.format(item['label'], item['sha256']))
        if notes:
            lines += ['', '本次更新', notes]
        return '\n'.join(lines) + '\n'

    @staticmethod
    def _version_info(item):
        if item['key'] == 'windows':
            return '{}（{}）'.format(item['version_text'], item['size_text'])
        if item['key'] == 'android':
            return '{}（versionCode {}，{}）'.format(
                item['version_text'], item['build'], item['size_text'])
        if item['key'] == 'ios':
            return '{}（Build {}，未签名 IPA，{}）'.format(
                item['version_text'], item['build'], item['size_text'])
        return item['version_text']

    @staticmethod
    def _release_tag(platform, version_text, build):
        if platform['key'] == 'ios':
            parts = version_text.split('.')
            short_version = '.'.join(parts[1:]) if len(parts) > 1 else version_text
            return platform['release'].format(short_version=short_version, build=build)
        return platform['release'].format(version=version_text)

    @staticmethod
    def _external_url(item):
        return 'https://github.com/{}/releases/download/{}/{}'.format(
            GITHUB_REPO, item['release_tag'], item['path'].name)

    def _replace_attachments(self, announcement, artifacts):
        for att in announcement.attachments.all():
            att.file.delete(save=False)
            att.delete()
        for item in artifacts:
            path = item['path']
            with path.open('rb') as fh:
                attachment = models.AnnouncementAttachment(
                    announcement=announcement,
                    name=path.name,
                    size=path.stat().st_size,
                )
                attachment.file.save(path.name, File(fh), save=True)
            self.stdout.write('  附件 {} -> {}'.format(item['label'], attachment.file.name))

    @staticmethod
    def _attachment_names(announcement):
        return sorted(announcement.attachments.values_list('name', flat=True))

    @staticmethod
    def _new_names(artifacts):
        return sorted(item['path'].name for item in artifacts)

    @staticmethod
    def _version_tuple(filename):
        match = VERSION_RE.search(filename)
        if not match:
            return (0, 0, 0)
        return tuple(int(part) for part in match.group(1).split('.'))

    @staticmethod
    def _build_number(filename):
        match = BUILD_RE.search(filename)
        return int(match.group(1)) if match else 0

    @staticmethod
    def _human_size(size):
        value = float(size)
        for unit in ('B', 'KB', 'MB', 'GB'):
            if value < 1024 or unit == 'GB':
                if unit == 'B':
                    return '{} B'.format(int(value))
                return '{:.1f} {}'.format(value, unit)
            value /= 1024
        return '{:.1f} GB'.format(value)

    def _project_dir(self):
        root = Path(settings.PROJECT_ROOT)
        for candidate in (root, root / 'projects' / 'cono_new'):
            if (candidate / 'windows' / 'build').is_dir():
                return candidate
        return root

    @staticmethod
    def _sha256(path):
        digest = hashlib.sha256()
        with path.open('rb') as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b''):
                digest.update(chunk)
        return digest.hexdigest()
