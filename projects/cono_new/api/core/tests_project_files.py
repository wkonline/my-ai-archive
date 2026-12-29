import datetime
import json
import os
import shutil
import tempfile
from io import StringIO
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from api.core import models
from api.core.project_files import (
    SYSTEM_FOLDERS, contract_base, contract_folder, create_folder,
    document_queryset, ensure_contract_folder, scan_project_files)


class ProjectFileTests(TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-project-files-')
        self.override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.override.enable()
        self.department = models.Department.objects.create(title='项目文件测试部')
        self.user = models.User.objects.create(
            username='project_file_tester', password='x', role='admin',
            id_number='110101199001010066', phone='13800000005',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        self.customer = models.Customer.objects.create(
            company_name='洛阳中壹马机械设备有限公司',
            phone='13800000000', address='洛阳', saler=self.user)
        self.contract = models.Contract.objects.create(
            order_number=52, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CN2026Z0403A',
            quantity=1, total_price=100)
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.warehouse = models.Warehouse.objects.create(
            name='项目文件仓库', address='测试地址')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='PF-TEST-001',
            warehouse=self.warehouse, description='测试产品')
        self.plan = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product, quantity=1, production_man=self.user,
            unit=1, configuration='测试配置',
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 2, 1))
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _base(self):
        return os.path.join(self.tmp_root, contract_folder(self.contract))

    def test_contract_folder_name(self):
        self.assertEqual(
            contract_folder(self.contract),
            '2026年度/052----CN2026Z0403A----洛阳中壹马机械设备有限公司')

    def test_contract_folder_name_strips_year_prefix(self):
        self.contract.order_number = 2026151
        self.assertEqual(
            contract_folder(self.contract),
            '2026年度/151----CN2026Z0403A----洛阳中壹马机械设备有限公司')

    def test_rename_contract_folder_strips_year_prefix(self):
        self.contract.order_number = 2026151
        self.contract.save(update_fields=['order_number'])
        old_name = '2026151----CN2026Z0403A----洛阳中壹马机械设备有限公司'
        new_name = '151----CN2026Z0403A----洛阳中壹马机械设备有限公司'
        old_path = '2026年度/' + old_name
        new_path = '2026年度/' + new_name
        old_abs = os.path.join(self.tmp_root, old_path)
        os.makedirs(os.path.join(old_abs, '装箱资料'))
        with open(os.path.join(old_abs, '装箱资料', 'test.pdf'), 'wb') as f:
            f.write(b'test')
        main = models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=old_path,
            name=old_name, parent_path='2026年度', is_system=True)
        child = models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=old_path + '/装箱资料',
            name='装箱资料', parent_path=old_path, is_system=True)
        doc = models.ProjectDocument.objects.create(
            contract=self.contract, folder=child,
            relative_path=old_path + '/装箱资料/test.pdf',
            filename='test.pdf', size=4)

        call_command('rename_contract_folder_seq', '--contract',
                     str(self.contract.id), stdout=StringIO())
        self.assertTrue(os.path.isdir(old_abs))
        self.assertFalse(os.path.isdir(os.path.join(self.tmp_root, new_path)))

        call_command('rename_contract_folder_seq', '--apply', '--contract',
                     str(self.contract.id), stdout=StringIO())
        self.assertFalse(os.path.isdir(old_abs))
        self.assertTrue(os.path.isdir(os.path.join(self.tmp_root, new_path)))
        main.refresh_from_db()
        child.refresh_from_db()
        doc.refresh_from_db()
        self.assertEqual(main.relative_path, new_path)
        self.assertEqual(main.name, new_name)
        self.assertEqual(child.relative_path, new_path + '/装箱资料')
        self.assertEqual(doc.relative_path, new_path + '/装箱资料/test.pdf')

    def test_ensure_contract_folder_uses_sequence_without_year(self):
        self.contract.order_number = 2026151
        self.contract.save(update_fields=['order_number'])
        ensure_contract_folder(self.contract)
        self.assertTrue(os.path.isdir(os.path.join(
            self.tmp_root,
            '2026年度/151----CN2026Z0403A----洛阳中壹马机械设备有限公司')))
        self.assertFalse(os.path.isdir(os.path.join(
            self.tmp_root,
            '2026年度/2026151----CN2026Z0403A----洛阳中壹马机械设备有限公司')))

    def test_ensure_contract_folder_migrates_legacy_sequence(self):
        self.contract.order_number = 2026151
        self.contract.save(update_fields=['order_number'])
        old_path = ('2026年度/2026151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        new_path = ('2026年度/151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        os.makedirs(os.path.join(self.tmp_root, old_path, '装箱资料'))
        models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=old_path,
            name=os.path.basename(old_path), parent_path='2026年度',
            is_system=True)

        ensure_contract_folder(self.contract)

        self.assertFalse(os.path.isdir(os.path.join(self.tmp_root, old_path)))
        self.assertTrue(os.path.isdir(os.path.join(self.tmp_root, new_path)))
        for name in SYSTEM_FOLDERS:
            self.assertTrue(os.path.isdir(os.path.join(
                self.tmp_root, new_path, name)))
        self.assertTrue(models.ProjectFolder.objects.filter(
            contract=self.contract, relative_path=new_path).exists())

    def test_ensure_contract_folder_merges_duplicate_folders(self):
        self.contract.order_number = 2026151
        self.contract.save(update_fields=['order_number'])
        old_path = ('2026年度/2026151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        new_path = ('2026年度/151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        old_abs = os.path.join(self.tmp_root, old_path)
        new_abs = os.path.join(self.tmp_root, new_path)
        os.makedirs(os.path.join(old_abs, '机构图纸', '2D'))
        os.makedirs(os.path.join(new_abs, '机构图纸', '2D'))
        with open(os.path.join(old_abs, '机构图纸', '2D', 'old.pdf'), 'wb') as f:
            f.write(b'old')
        with open(os.path.join(new_abs, '机构图纸', '2D', 'new.pdf'), 'wb') as f:
            f.write(b'new')
        old_folder = models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=old_path,
            name=os.path.basename(old_path), parent_path='2026年度',
            is_system=True)
        models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=new_path,
            name=os.path.basename(new_path), parent_path='2026年度',
            is_system=True)

        ensure_contract_folder(self.contract)

        self.assertFalse(os.path.isdir(old_abs))
        self.assertTrue(os.path.isfile(os.path.join(
            new_abs, '机构图纸', '2D', 'old.pdf')))
        self.assertTrue(os.path.isfile(os.path.join(
            new_abs, '机构图纸', '2D', 'new.pdf')))
        self.assertFalse(
            models.ProjectFolder.objects.filter(pk=old_folder.pk).exists())

    def test_scan_merges_duplicate_and_returns_one_root(self):
        self.contract.order_number = 2026151
        self.contract.save(update_fields=['order_number'])
        old_path = ('2026年度/2026151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        new_path = ('2026年度/151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        old_abs = os.path.join(self.tmp_root, old_path)
        new_abs = os.path.join(self.tmp_root, new_path)
        os.makedirs(os.path.join(old_abs, '机构图纸', '2D'))
        os.makedirs(os.path.join(new_abs, '机构图纸', '2D'))
        with open(os.path.join(old_abs, '机构图纸', '2D', 'old.pdf'), 'wb') as f:
            f.write(b'old')
        with open(os.path.join(new_abs, '机构图纸', '2D', 'new.pdf'), 'wb') as f:
            f.write(b'new')
        models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=old_path,
            name=os.path.basename(old_path), parent_path='2026年度',
            is_system=True)
        models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=new_path,
            name=os.path.basename(new_path), parent_path='2026年度',
            is_system=True)

        response = self.client.post(
            '/api/project-document/scan/',
            data={'contract': self.contract.id},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        tree = self.client.get(
            '/api/project-folder/tree/?contract={}'.format(self.contract.id),
            **self.auth)
        self.assertEqual(tree.status_code, 200, tree.content)
        roots = tree.json()
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]['relative_path'], new_path)
        self.assertFalse(os.path.isdir(old_abs))

    def test_scan_deletes_stale_duplicate_folder_indexes(self):
        self.contract.order_number = 2026151
        self.contract.save(update_fields=['order_number'])
        new_path = ('2026年度/151----CN2026Z0403A----'
                    '洛阳中壹马机械设备有限公司')
        new_abs = os.path.join(self.tmp_root, new_path)
        os.makedirs(os.path.join(new_abs, '机构图纸'))
        with open(os.path.join(new_abs, '机构图纸', 'keep.pdf'), 'wb') as f:
            f.write(b'keep')
        stale_paths = [
            '2026年度/2026151----CN2026Z0403A----洛阳中壹马机械设备有限公司',
            '2026年度/2026150----CN2026Z0403A----洛阳中壹马机械设备有限公司',
        ]
        for path in stale_paths:
            models.ProjectFolder.objects.create(
                contract=self.contract, relative_path=path,
                name=os.path.basename(path), parent_path='2026年度',
                is_system=True)
        models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=new_path,
            name=os.path.basename(new_path), parent_path='2026年度',
            is_system=True)

        response = self.client.post(
            '/api/project-document/scan/',
            data={'contract': self.contract.id},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        tree = self.client.get(
            '/api/project-folder/tree/?contract={}'.format(self.contract.id),
            **self.auth)
        self.assertEqual(tree.status_code, 200, tree.content)
        self.assertEqual(
            [row['relative_path'] for row in tree.json()], [new_path])
        self.assertFalse(models.ProjectFolder.objects.filter(
            contract=self.contract, relative_path__in=stale_paths).exists())

    def test_ensure_contract_folder(self):
        ensure_contract_folder(self.contract)
        base = self._base()
        for name in SYSTEM_FOLDERS:
            self.assertTrue(os.path.isdir(os.path.join(base, name)))
        self.assertEqual(
            models.ProjectFolder.objects.filter(
                contract=self.contract, is_system=True).count(),
            1 + len(SYSTEM_FOLDERS))

    def test_plan_create_creates_folder(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/', data={
                    'contract': self.contract.id,
                    'productcategory': self.category.id,
                    'product': self.product.id,
                    'quantity': 1,
                    'unit': 1,
                    'configuration': '测试配置',
                    'effective_date': '2026-01-01',
                    'delivery_date': '2026-02-01',
                }, content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 201, response.content)
        for name in SYSTEM_FOLDERS:
            self.assertTrue(os.path.isdir(os.path.join(self._base(), name)))

    def test_scan_detects_external_file(self):
        ensure_contract_folder(self.contract)
        folder = os.path.join(self._base(), '装箱资料')
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, '外部上传.pdf'), 'wb') as f:
            f.write(b'%PDF-1.4 external')
        stats, unmatched = scan_project_files(self.contract)
        self.assertEqual(stats['documents'], 1)
        self.assertEqual(stats['updated'], 1)
        doc = models.ProjectDocument.objects.get(filename='外部上传.pdf')
        self.assertEqual(doc.source, 'scan')
        self.assertEqual(doc.contract_id, self.contract.id)
        self.assertFalse(doc.missing)

    def test_scan_ignores_temp_files(self):
        ensure_contract_folder(self.contract)
        folder = os.path.join(self._base(), '装箱资料')
        os.makedirs(folder, exist_ok=True)
        for name in ('~~sync.tmp', '~$报告.docx', '正常文件.pdf'):
            with open(os.path.join(folder, name), 'wb') as f:
                f.write(b'x')

        stats, _unmatched = scan_project_files(self.contract)

        self.assertEqual(stats['documents'], 1)
        self.assertEqual(
            list(models.ProjectDocument.objects.values_list('filename', flat=True)),
            ['正常文件.pdf'])

    def test_upload_same_name_and_overwrite(self):
        ensure_contract_folder(self.contract)
        folder = contract_folder(self.contract) + '/装箱资料'
        first = self.client.post(
            '/api/project-document/upload/', data={
                'contract': self.contract.id, 'folder': folder,
                'file': SimpleUploadedFile(
                    '装箱单.pdf', b'%PDF-1.4 a',
                    content_type='application/pdf')}, **self.auth)
        self.assertEqual(first.status_code, 201, first.content)
        self.assertEqual(first.json()['filename'], '装箱单.pdf')

        second = self.client.post(
            '/api/project-document/upload/', data={
                'contract': self.contract.id, 'folder': folder,
                'file': SimpleUploadedFile(
                    '装箱单.pdf', b'%PDF-1.4 b',
                    content_type='application/pdf')}, **self.auth)
        self.assertEqual(second.status_code, 201, second.content)
        self.assertNotEqual(second.json()['filename'], '装箱单.pdf')
        self.assertTrue(second.json()['filename'].startswith('装箱单_'))

        third = self.client.post(
            '/api/project-document/upload/', data={
                'contract': self.contract.id, 'folder': folder,
                'overwrite': '1',
                'file': SimpleUploadedFile(
                    '装箱单.pdf', b'%PDF-1.4 c',
                    content_type='application/pdf')}, **self.auth)
        self.assertEqual(third.status_code, 201, third.content)
        self.assertEqual(third.json()['filename'], '装箱单.pdf')

    def test_delete_document_hard_deletes_index_and_file(self):
        ensure_contract_folder(self.contract)
        folder = contract_folder(self.contract) + '/装箱资料'
        uploaded = self.client.post(
            '/api/project-document/upload/', data={
                'contract': self.contract.id, 'folder': folder,
                'file': SimpleUploadedFile(
                    '删除测试.pdf', b'%PDF-1.4 delete',
                    content_type='application/pdf')}, **self.auth)
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        doc_id = uploaded.json()['id']
        relative_path = uploaded.json()['relative_path']

        deleted = self.client.delete(
            '/api/project-document/{}/'.format(doc_id), **self.auth)
        self.assertEqual(deleted.status_code, 204, deleted.content)
        self.assertFalse(
            models.ProjectDocument.objects.filter(pk=doc_id).exists())
        self.assertFalse(os.path.exists(os.path.join(self.tmp_root, relative_path)))

    def test_create_rename_delete_folder(self):
        ensure_contract_folder(self.contract)
        base = contract_folder(self.contract)
        created = self.client.post(
            '/api/project-folder/', data={
                'contract': self.contract.id, 'parent': base,
                'name': '自定义目录'}, content_type='application/json',
            **self.auth)
        self.assertEqual(created.status_code, 201, created.content)
        folder_id = created.json()['id']

        renamed = self.client.patch(
            '/api/project-folder/{}/'.format(folder_id),
            data={'name': '自定义目录2'},
            content_type='application/json', **self.auth)
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()['name'], '自定义目录2')

        deleted = self.client.delete(
            '/api/project-folder/{}/'.format(folder_id), **self.auth)
        self.assertEqual(deleted.status_code, 204, deleted.content)
        self.assertFalse(
            models.ProjectFolder.objects.filter(pk=folder_id).exists())

    def test_document_list_all_contract_files(self):
        ensure_contract_folder(self.contract)
        for name in ('装箱资料', '机构图纸'):
            path = os.path.join(self._base(), name)
            os.makedirs(path, exist_ok=True)
            with open(os.path.join(path, name + '.pdf'), 'wb') as f:
                f.write(b'%PDF-1.4')
        scan_project_files(self.contract)
        self.assertEqual(document_queryset(contract=self.contract).count(), 2)
        self.assertEqual(
            document_queryset(
                contract=self.contract,
                folder=contract_folder(self.contract) + '/装箱资料',
            ).count(),
            1,
        )
        doc = models.ProjectDocument.objects.get(filename='装箱资料.pdf')
        from api.core.serializers.project_files import ProjectDocumentSerializer
        data = ProjectDocumentSerializer(doc).data
        self.assertTrue(data['folder_path'].endswith('装箱资料'))

    def test_contract_base_finds_folder_in_other_year(self):
        actual = '2027年度/052----CN2026Z0403A----旧客户名'
        os.makedirs(os.path.join(self.tmp_root, actual), exist_ok=True)

        self.assertEqual(contract_base(self.contract), actual)

    def test_create_folder_uses_actual_base(self):
        actual = '2026年度/052----CN2026Z0403A----旧客户名'
        os.makedirs(os.path.join(self.tmp_root, actual), exist_ok=True)
        models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=actual,
            name='052----CN2026Z0403A----旧客户名',
            parent_path='2026年度', is_system=True)
        folder = create_folder(self.contract, actual, '自定义目录')
        self.assertEqual(folder.relative_path, actual + '/自定义目录')
        self.assertTrue(os.path.isdir(
            os.path.join(self.tmp_root, actual, '自定义目录')))

    def test_system_folder_cannot_delete(self):
        ensure_contract_folder(self.contract)
        folder = models.ProjectFolder.objects.get(
            relative_path=contract_folder(self.contract) + '/装箱资料')
        response = self.client.delete(
            '/api/project-folder/{}/'.format(folder.id), **self.auth)
        self.assertEqual(response.status_code, 400, response.content)

    def test_tree(self):
        ensure_contract_folder(self.contract)
        response = self.client.get(
            '/api/project-folder/tree/?contract={}'.format(self.contract.id),
            **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        tree = response.json()
        self.assertEqual(len(tree), 1)
        self.assertEqual(len(tree[0]['children']), len(SYSTEM_FOLDERS))

    def test_contracts_dropdown(self):
        models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product, quantity=1, production_man=self.user,
            unit=1, configuration='测试配置',
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 2, 1))
        other = models.Contract.objects.create(
            order_number=53, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CN2026Z0404A',
            quantity=1, total_price=100)
        models.Plan.objects.create(
            contract=other, productcategory=self.category,
            product=self.product, quantity=1, production_man=self.user,
            unit=1, configuration='测试配置',
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 2, 1))
        models.Contract.objects.create(
            order_number=54, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CN2026Z0405A',
            quantity=1, total_price=100)
        response = self.client.get('/api/project-folder/contracts/', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()
        self.assertEqual(
            [r['contract_number'] for r in rows],
            ['CN2026Z0404A', 'CN2026Z0403A'])
        self.assertEqual(rows[1]['customer_name'], '洛阳中壹马机械设备有限公司')

    def test_root_and_children(self):
        ensure_contract_folder(self.contract)
        response = self.client.get(
            '/api/project-folder/root/?contract={}'.format(self.contract.id),
            **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        root = response.json()
        self.assertEqual(
            root['name'], '052----CN2026Z0403A----洛阳中壹马机械设备有限公司')
        self.assertFalse(root['leaf'])
        response = self.client.get(
            '/api/project-folder/children/?contract={}&folder={}'.format(
                self.contract.id, root['relative_path']),
            **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        children = response.json()
        self.assertEqual({c['name'] for c in children}, set(SYSTEM_FOLDERS))
        self.assertTrue(all(c['leaf'] for c in children))

    def test_download_requires_login(self):
        ensure_contract_folder(self.contract)
        folder = contract_folder(self.contract) + '/装箱资料'
        response = self.client.post(
            '/api/project-document/upload/', data={
                'contract': self.contract.id, 'folder': folder,
                'file': SimpleUploadedFile(
                    '下载测试.pdf', b'%PDF-1.4 d',
                    content_type='application/pdf')}, **self.auth)
        self.assertEqual(response.status_code, 201, response.content)
        doc_id = response.json()['id']

        anon = self.client.get(
            '/api/project-document/{}/download/'.format(doc_id))
        self.assertEqual(anon.status_code, 401)
        ok = self.client.get(
            '/api/project-document/{}/download/'.format(doc_id), **self.auth)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok['Content-Type'], 'application/pdf')

    def test_download_permission(self):
        ensure_contract_folder(self.contract)
        folder = contract_folder(self.contract) + '/装箱资料'
        response = self.client.post(
            '/api/project-document/upload/', data={
                'contract': self.contract.id, 'folder': folder,
                'file': SimpleUploadedFile(
                    '权限测试.pdf', b'%PDF-1.4 e',
                    content_type='application/pdf')}, **self.auth)
        self.assertEqual(response.status_code, 201, response.content)
        doc_id = response.json()['id']

        models.AuthRole.objects.create(
            key='project_reader', name='项目只读',
            permissions=['project_file_list'])
        reader = models.User.objects.create(
            username='project_reader', password='x', role='project_reader',
            id_number='110101199001010077', phone='13800000006',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(reader).access_token
        auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

        listing = self.client.get(
            '/api/project-document/?contract={}'.format(self.contract.id),
            **auth)
        self.assertEqual(listing.status_code, 200, listing.content)
        denied = self.client.get(
            '/api/project-document/{}/download/'.format(doc_id), **auth)
        self.assertEqual(denied.status_code, 403, denied.content)

    def test_purge_project_file_index_command(self):
        relative = '2026年度/旧目录'
        folder = models.ProjectFolder.objects.create(
            contract=self.contract, relative_path=relative,
            name='旧目录', parent_path='2026年度', is_delete=True)
        doc = models.ProjectDocument.objects.create(
            contract=self.contract, folder=folder,
            relative_path=relative + '/旧文件.pdf',
            filename='旧文件.pdf', is_delete=True)

        out = StringIO()
        call_command('purge_project_file_index', stdout=out)
        self.assertIn('预演模式', out.getvalue())
        self.assertTrue(models.ProjectFolder.objects.filter(pk=folder.pk).exists())
        self.assertTrue(models.ProjectDocument.objects.filter(pk=doc.pk).exists())

        call_command('purge_project_file_index', '--apply', stdout=StringIO())
        self.assertFalse(models.ProjectFolder.objects.filter(pk=folder.pk).exists())
        self.assertFalse(models.ProjectDocument.objects.filter(pk=doc.pk).exists())


class ProjectFileScanCommandTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cono-project-scan-')
        self.state_path = os.path.join(self.tmp, 'project_scan_state.json')
        self.override = override_settings(
            PROJECT_FILE_SCAN_STATE=self.state_path,
            PROJECT_FILE_SCAN_HOUR=2,
            PROJECT_FILE_SCAN_WINDOW_HOURS=4,
        )
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _stats(self):
        return {'root_exists': True, 'folders': 1, 'documents': 2,
                'updated': 1, 'missing': 0}

    @patch('api.core.management.commands.scan_project_files.scan_files')
    @patch('api.core.management.commands.scan_project_files.timezone.localtime')
    def test_due_runs_once_per_day_in_window(self, localtime, scan_files):
        localtime.return_value = timezone.make_aware(
            datetime.datetime(2026, 12, 10, 2, 30))
        scan_files.return_value = (self._stats(), [])

        call_command('scan_project_files', if_due=True, stdout=StringIO())
        scan_files.assert_called_once()
        with open(self.state_path, encoding='utf-8') as fh:
            state = json.load(fh)
        self.assertEqual(state['last_run_date'], '2026-12-10')

        scan_files.reset_mock()
        out = StringIO()
        call_command('scan_project_files', if_due=True, verbose=True,
                     stdout=out)
        scan_files.assert_not_called()
        self.assertIn('今天已扫描过', out.getvalue())

    @patch('api.core.management.commands.scan_project_files.scan_files')
    @patch('api.core.management.commands.scan_project_files.timezone.localtime')
    def test_due_skips_outside_idle_window(self, localtime, scan_files):
        localtime.return_value = timezone.make_aware(
            datetime.datetime(2026, 12, 10, 10, 0))
        out = StringIO()

        call_command('scan_project_files', if_due=True, verbose=True,
                     stdout=out)

        scan_files.assert_not_called()
        self.assertIn('不在空闲窗口', out.getvalue())
        self.assertFalse(os.path.exists(self.state_path))

    @patch('api.core.management.commands.scan_project_files.scan_files')
    @patch('api.core.management.commands.scan_project_files.timezone.localtime')
    def test_force_runs_even_if_already_done(self, localtime, scan_files):
        localtime.return_value = timezone.make_aware(
            datetime.datetime(2026, 12, 10, 10, 0))
        scan_files.return_value = (self._stats(), [])
        with open(self.state_path, 'w', encoding='utf-8') as fh:
            json.dump({'last_run_date': '2026-12-10'}, fh)

        call_command('scan_project_files', if_due=True, force=True,
                     stdout=StringIO())

        scan_files.assert_called_once()

    @patch('api.core.management.commands.scan_project_files.scan_files')
    def test_root_missing_does_not_mark_done(self, scan_files):
        scan_files.return_value = ({'root_exists': False}, [])

        with self.assertRaises(SystemExit):
            call_command('scan_project_files', force=True,
                         stdout=StringIO(), stderr=StringIO())

        self.assertFalse(os.path.exists(self.state_path))

    @patch('api.core.management.commands.scan_project_files._root_looks_empty')
    @patch('api.core.management.commands.scan_project_files._indexed_document_count')
    @patch('api.core.management.commands.scan_project_files.scan_files')
    def test_empty_share_is_not_treated_as_all_missing(
            self, scan_files, indexed_count, root_empty):
        indexed_count.return_value = 5
        root_empty.return_value = True

        with self.assertRaises(SystemExit):
            call_command('scan_project_files', force=True,
                         stdout=StringIO(), stderr=StringIO())

        scan_files.assert_not_called()
        self.assertFalse(os.path.exists(self.state_path))


class ProjectTempFileCleanupTests(TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-project-temp-')
        self.override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.override.enable()
        self.folder = os.path.join(self.tmp_root, '2026年度', '001----TEST----客户')
        os.makedirs(self.folder, exist_ok=True)
        for name in ('~~sync.tmp', '~$报告.docx', '正常文件.pdf'):
            with open(os.path.join(self.folder, name), 'wb') as f:
                f.write(b'x')
            models.ProjectDocument.objects.create(
                relative_path='2026年度/001----TEST----客户/{}'.format(name),
                filename=name, size=1)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_dry_run_keeps_files_and_index(self):
        out = StringIO()
        call_command('clean_project_temp_files', stdout=out)

        self.assertIn('临时文件 2 个，索引记录 2 条', out.getvalue())
        self.assertEqual(
            models.ProjectDocument.objects.count(), 3)
        for name in ('~~sync.tmp', '~$报告.docx', '正常文件.pdf'):
            self.assertTrue(os.path.exists(os.path.join(self.folder, name)))

    def test_apply_deletes_temp_files_and_index_rows(self):
        out = StringIO()
        call_command('clean_project_temp_files', apply=True, stdout=out)

        self.assertIn('已删除文件 2 个，索引记录 2 条', out.getvalue())
        self.assertFalse(os.path.exists(os.path.join(self.folder, '~~sync.tmp')))
        self.assertFalse(os.path.exists(os.path.join(self.folder, '~$报告.docx')))
        self.assertTrue(os.path.exists(os.path.join(self.folder, '正常文件.pdf')))
        self.assertEqual(
            list(models.ProjectDocument.objects.values_list('filename', flat=True)),
            ['正常文件.pdf'])
