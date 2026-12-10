"""发布 App 1.8.0 下载公告（Windows / Android / iOS）。

安装包来自仓库 projects/cono_new/{windows,android,ios}/build；部署脚本会把整仓
同步到 NAS 的 /app，因此 cono_api 容器里能直接读到这些文件。

    python manage.py publish_app_release_announcement
    python manage.py publish_app_release_announcement --force
    python manage.py publish_app_release_announcement --publisher admin
"""
import hashlib
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from api.core import models

TITLE = '科诺 App 1.8.0 发布：Windows / Android / iOS 下载'

ARTIFACTS = (
    {
        'label': 'Windows',
        'path': 'windows/build/ConoAftersales-Setup-1.8.0.exe',
        'sha256': 'f6b2b90db53f14b53e98d50c0652ab668fafab771b5e681b8f3edb619b1761a7',
    },
    {
        'label': 'Android',
        'path': 'android/build/ConoAftersales-1.8.0-build11.apk',
        'sha256': 'ef07599b878321036075e1ebe40e0c4a06f8fa5e687fe38d66eab39a7557ae7a',
    },
    {
        'label': 'iOS',
        'path': 'ios/build/ConoAftersales-1.8.0-build30.ipa',
        'sha256': '15752a8f780f811d0a7f31bacd4478a88f956a50c6dd1b8d36d00406ea2991c7',
    },
)

CONTENT = """科诺 App 1.8.0 正式发布，Windows、Android、iOS 三端安装包已放到下方附件。

版本信息
- Windows：1.8.0（安装包 1.8.0.25）
- Android：1.8.0（versionCode 11）
- iOS：1.8.0（Build 30，未签名 IPA）

下载地址（外网）
- Windows：https://github.com/wkonline/my-ai-archive/releases/download/windows-v1.8.0/ConoAftersales-Setup-1.8.0.exe
- Android：https://github.com/wkonline/my-ai-archive/releases/download/android-v1.8.0/ConoAftersales-1.8.0-build11.apk
- iOS：https://github.com/wkonline/my-ai-archive/releases/download/ios-native-v8.0-build30/ConoAftersales-1.8.0-build30.ipa

内网下载
- 直接点击下方附件，速度更快，不依赖外网。

安装说明
- Windows：双击 Setup 安装；如提示缺少 WebView2，请先安装微软 WebView2 Runtime。
- Android：允许“安装未知来源应用”后安装 APK。
- iOS：IPA 未签名，请使用 AltStore、Sideloadly 等工具自签后安装。

SHA256 校验
- Windows：f6b2b90db53f14b53e98d50c0652ab668fafab771b5e681b8f3edb619b1761a7
- Android：ef07599b878321036075e1ebe40e0c4a06f8fa5e687fe38d66eab39a7557ae7a
- iOS：15752a8f780f811d0a7f31bacd4478a88f956a50c6dd1b8d36d00406ea2991c7

本次更新
- 新增合同：产品名称支持搜索；选中产品名称后自动加载对应产品型号
- 应收应付：开票未付款 / 未开票未付款改为 Tab 切换
- 用户管理列表分页修复，不再只显示 15 条
"""


class Command(BaseCommand):
    help = '发布 App 1.8.0 下载公告（含 Windows / Android / iOS 安装包附件）'

    def add_arguments(self, parser):
        parser.add_argument('--force', action='store_true',
                            help='公告已存在时删除并重建')
        parser.add_argument('--publisher', default='',
                            help='发布人用户名，默认取第一个 admin 账号')

    def handle(self, *args, **options):
        existing = models.Announcement.objects.filter(title=TITLE).first()
        if existing and not options['force']:
            self.stdout.write('公告已存在，跳过（需要重建请加 --force）')
            return
        if existing:
            for att in existing.attachments.all():
                att.file.delete(save=False)
            existing.delete()

        publisher = self._publisher(options['publisher'])
        paths = [(item, self._artifact_path(item)) for item in ARTIFACTS]
        for item, path in paths:
            actual = self._sha256(path)
            if actual != item['sha256']:
                raise CommandError(
                    '安装包校验失败：{}（期望 {}，实际 {}）'.format(
                        path, item['sha256'], actual))

        with transaction.atomic():
            announcement = models.Announcement.objects.create(
                title=TITLE,
                content=CONTENT,
                kind=1,
                is_top=True,
                is_active=True,
                publisher=publisher,
            )
            for item, path in paths:
                with path.open('rb') as fh:
                    attachment = models.AnnouncementAttachment(
                        announcement=announcement,
                        name=path.name,
                        size=path.stat().st_size,
                    )
                    attachment.file.save(path.name, File(fh), save=True)
                self.stdout.write('  附件 {} -> {}'.format(item['label'], attachment.file.name))

        self.stdout.write(self.style.SUCCESS(
            '公告已发布：{}（{} 个附件，发布人 {}）'.format(
                announcement.title, announcement.attachments.count(), publisher.username)))

    def _publisher(self, username):
        if username:
            user = models.User.objects.filter(username=username).first()
            if user is None:
                raise CommandError('发布人不存在：{}'.format(username))
            return user
        user = models.User.objects.filter(role='admin').order_by('id').first()
        if user is None:
            user = models.User.objects.order_by('id').first()
        if user is None:
            raise CommandError('数据库里没有用户，无法确定公告发布人')
        return user

    def _project_dir(self):
        root = Path(settings.PROJECT_ROOT)
        for candidate in (root, root / 'projects' / 'cono_new'):
            if (candidate / 'windows' / 'build').is_dir():
                return candidate
        return root

    def _artifact_path(self, item):
        path = self._project_dir() / item['path']
        if not path.is_file():
            raise CommandError('找不到安装包：{}'.format(path))
        return path

    @staticmethod
    def _sha256(path):
        digest = hashlib.sha256()
        with path.open('rb') as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b''):
                digest.update(chunk)
        return digest.hexdigest()
