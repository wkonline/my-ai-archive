import datetime
import shutil
import tempfile
from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework_simplejwt.tokens import RefreshToken

from api.core import models
from api.core.plan_remark_parser import parse_project_parameters


class PlanBulkCreateTests(TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-plan-bulk-')
        self.override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.override.enable()
        self.department = models.Department.objects.create(title='计划批量测试部')
        self.user = models.User.objects.create(
            username='plan_bulk_tester', password='x', role='admin',
            id_number='110101199001010077', phone='13800000006',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        self.customer = models.Customer.objects.create(
            company_name='批量计划客户', saler=self.user)
        self.contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='PLAN-BULK-001',
            quantity=3, total_price=Decimal('300.00'))
        self.warehouse = models.Warehouse.objects.create(
            name='批量计划仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product1 = models.Product.objects.create(
            productcategory=self.category, model='BULK-500',
            warehouse=self.warehouse)
        self.product2 = models.Product.objects.create(
            productcategory=self.category, model='BULK-800',
            warehouse=self.warehouse)
        for product, quantity in ((self.product1, 2), (self.product2, 1)):
            models.Contract_Product.objects.create(
                contract=self.contract,
                category=self.category, product=product,
                contract_type='sale', quantity=quantity,
                price=Decimal('100.00'), total_price=Decimal('100.00'))
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _item(self, product, quantity, **overrides):
        data = {
            'contract': self.contract.id,
            'productcategory': self.category.id,
            'product': product.id,
            'quantity': quantity,
            'unit': 1,
            'configuration': '测试配置',
            'effective_date': '2026-01-01',
            'delivery_date': '2026-02-01',
        }
        data.update(overrides)
        return data

    def _contract_for_category(self, number, category):
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number=number,
            quantity=1, total_price=Decimal('100.00'))
        product = models.Product.objects.create(
            productcategory=category, model='MODEL-' + number,
            warehouse=self.warehouse)
        models.Contract_Product.objects.create(
            contract=contract, category=category,
            product=product, contract_type='sale', quantity=1,
            price=Decimal('100.00'), total_price=Decimal('100.00'))
        return contract

    def test_project_options_only_include_target_categories(self):
        chopper = models.ProductCategory.objects.create(name='感应斩波电源')
        by_id_10 = models.ProductCategory.objects.get_or_create(
            id=10, defaults={'name': '十号产品分类'})[0]
        by_id_20 = models.ProductCategory.objects.get_or_create(
            id=20, defaults={'name': '二十号产品分类'})[0]
        unrelated = models.ProductCategory.objects.create(name='其他产品分类')
        included = [
            self.contract,
            self._contract_for_category('PLAN-BULK-CHOP', chopper),
            self._contract_for_category('PLAN-BULK-ID10', by_id_10),
            self._contract_for_category('PLAN-BULK-ID20', by_id_20),
        ]
        excluded = self._contract_for_category('PLAN-BULK-OTHER', unrelated)

        response = self.client.get('/api/plan/project-options/', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        ids = {row['id'] for row in response.json()['results']}
        self.assertTrue({contract.id for contract in included} <= ids)
        self.assertNotIn(excluded.id, ids)

    def test_project_options_excludes_contracts_with_active_plans(self):
        models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product1, quantity=1, unit=1, configuration='测试配置',
            production_man=self.user,
            effective_date='2026-01-01', delivery_date='2026-03-01')

        response = self.client.get('/api/plan/project-options/', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn(
            self.contract.id, {row['id'] for row in response.json()['results']})

        models.Plan.objects.filter(contract=self.contract).update(is_delete=True)
        response = self.client.get('/api/plan/project-options/', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(
            self.contract.id, {row['id'] for row in response.json()['results']})

    def test_contract_products_excludes_unrelated_categories(self):
        unrelated = models.ProductCategory.objects.create(name='其他产品分类')
        product = models.Product.objects.create(
            productcategory=unrelated, model='BULK-OTHER',
            warehouse=self.warehouse)
        models.Contract_Product.objects.create(
            contract=self.contract, category=unrelated,
            product=product, contract_type='sale', quantity=1,
            price=Decimal('100.00'), total_price=Decimal('100.00'))

        response = self.client.get(
            '/api/plan/contract-products/',
            {'contract': self.contract.id}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['product_model'] for row in response.json()['results']],
            ['BULK-500', 'BULK-800'])

    def test_bulk_create_rejects_unrelated_category(self):
        unrelated = models.ProductCategory.objects.create(name='其他产品分类')
        product = models.Product.objects.create(
            productcategory=unrelated, model='BULK-OTHER-CREATE',
            warehouse=self.warehouse)
        contract = self._contract_for_category('PLAN-BULK-OTHER', unrelated)

        response = self.client.post('/api/plan/bulk-create/', data={
            'items': [self._item(product, 1, contract=contract.id,
                                  productcategory=unrelated.id)],
        }, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('感应加热电源', str(response.json()))

    def test_contract_products_returns_both_products(self):
        response = self.client.get(
            '/api/plan/contract-products/',
            {'contract': self.contract.id}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        results = response.json()['results']
        self.assertEqual(len(results), 2)
        self.assertEqual(
            [row['product_model'] for row in results], ['BULK-500', 'BULK-800'])
        self.assertEqual([row['quantity'] for row in results], [2, 1])

    def _attach_power_model_record(
            self, model_code, name='标准、单工位、触摸屏', code='01',
            industry_code='H', industry_name='淬火热处理行业'):
        version = models.PowerModelRuleVersion.objects.get(is_current=True)
        return models.PowerModelRecord.objects.create(
            model_code=model_code, industry_code=industry_code,
            parameter_snapshot={'segments': [
                {'field_key': 'industry', 'field_name': '应用行业',
                 'code': industry_code, 'display': industry_name},
                {'field_key': 'attachment', 'field_name': '附件编码',
                 'code': code, 'display': name},
            ]},
            rule_version=version)

    def test_plan_list_includes_full_power_model_info(self):
        version = models.PowerModelRuleVersion.objects.get(is_current=True)
        models.PowerModelRecord.objects.create(
            model_code=self.product1.model, industry_code='H',
            parameter_snapshot={'segments': [
                {'field_key': 'rating', 'field_name': '额定功率',
                 'code': '30/60', 'display': '30/60'},
                {'field_key': 'topology', 'field_name': '拓扑结构',
                 'code': 'P', 'display': '并联谐振结构'},
                {'field_key': 'control_mode', 'field_name': '控制方式',
                 'code': 'D', 'display': '数字控制'},
                {'field_key': 'output_value', 'field_name': '最高工作频率/最大电流',
                 'code': '20', 'display': '20', 'unit': 'kHz'},
                {'field_key': 'regulation_mode', 'field_name': '调功方式',
                 'code': 'C', 'display': '斩波调功'},
                {'field_key': 'industry', 'field_name': '应用行业',
                 'code': 'H', 'display': '淬火热处理行业'},
                {'field_key': 'attachment', 'field_name': '附件编码',
                 'code': '99', 'display': '标准附件'},
            ]},
            rule_version=version)
        self._project_plan(self.product1, 2)

        response = self.client.get('/api/plan/', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        row = response.json()['results'][0]
        info = row['power_model_info']
        self.assertEqual(info['rated_power'], '30/60kW')
        self.assertEqual(info['topology'], '并联谐振结构')
        self.assertEqual(info['control_mode'], '数字控制')
        self.assertEqual(info['output_value'], '20kHz')
        self.assertEqual(info['regulation_mode'], '斩波调功')
        self.assertEqual(info['industry'], '淬火热处理行业')
        self.assertEqual(info['industry_code'], 'H')
        self.assertEqual(info['attachment_code'], '99')
        self.assertEqual(info['attachment_name'], '标准附件')

    def test_contract_products_include_power_model_attachment(self):
        self._attach_power_model_record('BULK-500')

        response = self.client.get(
            '/api/plan/contract-products/',
            {'contract': self.contract.id}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        results = response.json()['results']
        self.assertEqual(results[0]['industry_attachment_name'], '标准、单工位、触摸屏')
        self.assertEqual(results[0]['industry_attachment_code'], '01')
        self.assertEqual(results[1]['industry_attachment_name'], '')

    def test_plan_attachment_display_falls_back_to_power_model_record(self):
        self._attach_power_model_record('BULK-500')
        plan = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product1, quantity=1, unit=1, configuration='',
            production_man=self.user,
            effective_date='2026-01-01', delivery_date='2026-03-01')

        response = self.client.get(
            '/api/plan/{}/'.format(plan.id), **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            response.json()['industry_attachment_display'],
            '01 · 标准、单工位、触摸屏')

    def test_plan_attachment_display_uses_current_attachment_name(self):
        self._attach_power_model_record(
            'BULK-500', name='旧附件名称', code='13')
        plan = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product1, quantity=1, unit=1, configuration='',
            production_man=self.user,
            industry_attachment_code='01',
            industry_attachment_name='旧附件名称',
            effective_date='2026-01-01', delivery_date='2026-03-01')

        response = self.client.get(
            '/api/plan/{}/'.format(plan.id), **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            response.json()['industry_attachment_display'],
            '13 · 标准、双工位、工控机、隔离采样、接地保护、电子切换器')

    def test_product_power_info_returns_attachment(self):
        self._attach_power_model_record('BULK-500')

        response = self.client.get(
            '/api/plan/product-power-info/',
            {'product': self.product1.id}, **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['industry_attachment_name'], '标准、单工位、触摸屏')
        self.assertEqual(response.json()['industry_attachment_code'], '01')

        missing = self.client.get(
            '/api/plan/product-power-info/',
            {'product': self.product2.id}, **self.auth)
        self.assertEqual(missing.json()['industry_attachment_name'], '')

    def _project_parameters(self, **overrides):
        data = {
            'cabinet_color': 'RAL7035(偏白)',
            'air_condition_direction': 'left',
            'water_port_direction': 'right',
            'cable_set_count': 3,
            'cables': [
                {'cable_type': 'load', 'specification': '4mm²',
                 'length': '12.50', 'count': 2, 'remark': '主回路'},
                {'cable_type': 'communication', 'specification': '1.5mm²',
                 'length': '8.00', 'count': 1, 'remark': ''},
            ],
        }
        data.update(overrides)
        return data

    def test_bulk_create_saves_one_project_parameter_set(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [
                        self._item(
                            self.product1, 1,
                            industry_attachment_name='标准、单工位、触摸屏',
                            industry_attachment_code='01'),
                        self._item(
                            self.product2, 1,
                            industry_attachment_name='双工位附件',
                            industry_attachment_code='02'),
                    ],
                    'project_parameters': self._project_parameters(),
                }, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7035(偏白)')
        self.assertEqual(parameter.air_condition_direction, 'left')
        self.assertEqual(parameter.water_port_direction, 'right')
        self.assertEqual(parameter.cables.count(), 2)
        self.assertEqual(
            sorted(cable.specification for cable in parameter.cables.all()),
            ['1.5mm²', '4mm²'])
        self.assertEqual(parameter.cable_set_count, 3)

        plans = models.Plan.objects.filter(
            contract=self.contract, is_delete=False).order_by('product__model')
        self.assertEqual(plans.count(), 2)
        self.assertEqual(
            [plan.industry_attachment_name for plan in plans],
            ['标准、单工位、触摸屏', '双工位附件'])

        listed = self.client.get('/api/plan/', **self.auth)
        rows = [
            item for item in listed.json()['results']
            if item['contract'] == self.contract.id
        ]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row['project_parameters']['cabinet_color_display'], 'RAL7035(偏白)')
            self.assertEqual(
                row['project_parameters']['air_condition_direction_display'], '左侧')
            self.assertEqual(len(row['project_parameters']['cables']), 2)

    def test_cable_specification_is_optional(self):
        parameters = self._project_parameters(cables=[
            {'cable_type': 'load', 'specification': '',
             'length': '5.00', 'count': 1, 'remark': ''},
        ])
        parameters.pop('cable_set_count')
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [self._item(self.product1, 1)],
                    'project_parameters': parameters,
                }, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        cable = models.PlanCable.objects.get(parameter__contract=self.contract)
        self.assertEqual(cable.specification, '')
        self.assertEqual(cable.parameter.cable_set_count, 1)

    def _source_plan_for_copy(self):
        source = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product1, quantity=2, unit=2, configuration='原备注',
            production_man=self.user,
            industry_attachment_name='标准、单工位、触摸屏',
            industry_attachment_code='01',
            effective_date='2026-01-01', delivery_date='2026-03-01')
        parameter = models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7045-灰',
            air_condition_direction='right', water_port_direction='left',
            display_mode='closed', display_device='12inch', cable_set_count=3)
        models.PlanCable.objects.create(
            parameter=parameter, cable_type='load', specification='4mm²',
            length=Decimal('5.00'), count=2, remark='主回路')
        return source

    def test_copy_plan_to_existing_contract(self):
        source = self._source_plan_for_copy()
        target = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='PLAN-BULK-COPY',
            quantity=1, total_price=Decimal('100.00'))
        target_parameter = models.PlanProjectParameter.objects.create(
            contract=target, cabinet_color='RAL7035(偏白)')

        response = self.client.post(
            '/api/plan/{}/copy/'.format(source.id),
            {'project_number': target.contract_number},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        copied = models.Plan.objects.get(pk=response.json()['id'])
        self.assertEqual(copied.contract_id, target.id)
        self.assertEqual(copied.product_id, source.product_id)
        self.assertEqual(copied.quantity, 2)
        self.assertEqual(copied.unit, 2)
        self.assertEqual(copied.configuration, '原备注')
        self.assertEqual(copied.industry_attachment_code, '01')
        self.assertEqual(copied.completed_status, models.Plan.STATUS_PENDING)
        target_parameter.refresh_from_db()
        self.assertEqual(target_parameter.cabinet_color, 'RAL7035(偏白)')
        self.assertEqual(target_parameter.cables.count(), 0)

    def test_copy_plan_to_new_reserve_number_copies_project_parameters(self):
        source = self._source_plan_for_copy()

        response = self.client.post(
            '/api/plan/{}/copy/'.format(source.id),
            {'project_number': 'copy-new-01'},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        copied = models.Plan.objects.get(pk=response.json()['id'])
        self.assertIsNone(copied.contract_id)
        self.assertEqual(copied.reserve_batch.code, 'COPY-NEW-01')
        self.assertEqual(copied.plan_number, 'COPY-NEW-01')
        self.assertEqual(copied.configuration, '原备注')
        self.assertEqual(copied.industry_attachment_name, '标准、单工位、触摸屏')
        self.assertEqual(copied.effective_date, datetime.date(2026, 1, 1))
        parameter = models.PlanProjectParameter.objects.get(
            reserve_batch=copied.reserve_batch)
        self.assertEqual(parameter.cabinet_color, 'RAL7045-灰')
        self.assertEqual(parameter.air_condition_direction, 'right')
        cable = parameter.cables.get()
        self.assertEqual(cable.specification, '4mm²')
        self.assertEqual(cable.length, Decimal('5.00'))
        self.assertEqual(cable.count, 2)
        self.assertEqual(parameter.cable_set_count, 3)

    def test_copy_plan_rejects_same_project_number(self):
        source = self._source_plan_for_copy()

        response = self.client.post(
            '/api/plan/{}/copy/'.format(source.id),
            {'project_number': self.contract.contract_number},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('project_number', response.json())

    def test_project_copy_copies_all_plans_and_parameters(self):
        first = self._source_plan_for_copy()
        second = self._project_plan(self.product2, 1, '第二条')

        response = self.client.post(
            '/api/plan/project-copy/',
            {'contract': self.contract.id, 'project_number': 'project-copy-01'},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['created'], 2)
        copied = models.Plan.objects.filter(
            reserve_batch__code='PROJECT-COPY-01', is_delete=False)
        self.assertEqual(copied.count(), 2)
        self.assertEqual(
            {plan.product_id for plan in copied}, {first.product_id, second.product_id})
        parameter = models.PlanProjectParameter.objects.get(
            reserve_batch__code='PROJECT-COPY-01')
        self.assertEqual(parameter.cabinet_color, 'RAL7045-灰')
        self.assertEqual(parameter.cables.count(), 1)

    def test_project_delete_soft_deletes_all_plans(self):
        first = self._source_plan_for_copy()
        second = self._project_plan(self.product2)

        response = self.client.post(
            '/api/plan/project-delete/',
            {'contract': self.contract.id},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['removed'], 2)
        self.assertFalse(models.Plan.objects.filter(
            pk__in=[first.id, second.id], is_delete=False).exists())

    def test_project_delete_rejects_plan_with_task(self):
        plan = self._source_plan_for_copy()
        models.ProductionTask.objects.create(
            contract=plan, date=datetime.date(2026, 1, 2), quantity=1,
            production_man=self.user)

        response = self.client.post(
            '/api/plan/project-delete/',
            {'contract': self.contract.id},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 400, response.content)
        self.assertTrue(models.Plan.objects.filter(
            pk=plan.id, is_delete=False).exists())

    def _project_plan(self, product, quantity=1, configuration=''):
        return models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=product, quantity=quantity, unit=1,
            configuration=configuration, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 3, 1))

    def test_project_detail_returns_all_plans_and_parameters(self):
        first = self._project_plan(self.product1, 2, '第一条')
        second = self._project_plan(self.product2, 1, '第二条')
        models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7045-灰')

        response = self.client.get(
            '/api/plan/project-detail/',
            {'contract': self.contract.id}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['project']['contract'], self.contract.id)
        self.assertEqual(
            {row['id'] for row in data['results']}, {first.id, second.id})
        self.assertEqual(
            data['project_parameters']['cabinet_color'], 'RAL7045-灰')

    def test_project_bulk_update_updates_adds_and_removes(self):
        first = self._project_plan(self.product1, 2, '旧备注')
        second = self._project_plan(self.product2, 1, '待删除')
        product3 = models.Product.objects.create(
            productcategory=self.category, model='BULK-1200',
            warehouse=self.warehouse)
        models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7045-灰')

        response = self.client.post(
            '/api/plan/project-bulk-update/',
            {
                'contract': self.contract.id,
                'effective_date': '2026-01-01',
                'delivery_date': '2026-03-01',
                'quantity_reason': '客户调整计划量',
                'items': [
                    {
                        'id': first.id,
                        'productcategory': self.category.id,
                        'product': self.product1.id,
                        'quantity': 3, 'unit': 1, 'configuration': '新备注',
                    },
                    {
                        'productcategory': self.category.id,
                        'product': product3.id,
                        'quantity': 2, 'unit': 2, 'configuration': '新增备注',
                    },
                ],
                'removed_ids': [second.id],
                'project_parameters': {
                    'cabinet_color': 'RAL7035(偏白)',
                    'air_condition_direction': 'left',
                    'water_port_direction': 'right',
                    'display_mode': 'open',
                    'display_device': '10inch',
                    'cable_set_count': 4,
                    'cables': [{
                        'cable_type': 'load',
                        'specification': 'RYJVS-33*2*1.5',
                        'length': '6.50', 'count': 2, 'remark': '主回路',
                    }],
                },
            },
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['updated'], 1)
        self.assertEqual(response.json()['created'], 1)
        self.assertEqual(response.json()['removed'], 1)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.quantity, 3)
        self.assertEqual(first.configuration, '新备注')
        self.assertTrue(second.is_delete)
        created = models.Plan.objects.get(
            contract=self.contract, product=product3, is_delete=False)
        self.assertEqual(created.quantity, 2)
        self.assertEqual(created.configuration, '新增备注')
        parameter = models.PlanProjectParameter.objects.get(
            contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7035(偏白)')
        self.assertEqual(parameter.water_port_direction, 'right')
        cable = parameter.cables.get()
        self.assertEqual(cable.specification, 'RYJVS-33*2*1.5')
        self.assertEqual(cable.length, Decimal('6.50'))
        self.assertEqual(parameter.cable_set_count, 4)
        log = models.PlanQuantityLog.objects.get(plan=first)
        self.assertEqual(log.reason, '客户调整计划量')

    def test_project_bulk_update_reserve_project(self):
        batch = models.ReserveBatch.objects.create(code='RES-EDIT-1')
        plan = models.Plan.objects.create(
            contract=None, reserve_batch=batch, contract_reserve=batch.code,
            productcategory=self.category, product=self.product1,
            quantity=1, unit=1, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 3, 1))
        response = self.client.post(
            '/api/plan/project-bulk-update/',
            {
                'reserve_batch': batch.id,
                'effective_date': '2026-01-01',
                'delivery_date': '2026-03-01',
                'quantity_reason': '备用计划调整',
                'items': [{
                    'id': plan.id,
                    'productcategory': self.category.id,
                    'product': self.product1.id,
                    'quantity': 2, 'unit': 1, 'configuration': '备用备注',
                }],
                'removed_ids': [],
            },
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        plan.refresh_from_db()
        self.assertEqual(plan.quantity, 2)
        self.assertEqual(plan.configuration, '备用备注')
        self.assertEqual(plan.reserve_batch_id, batch.id)

    def test_project_bulk_update_requires_quantity_reason(self):
        plan = self._project_plan(self.product1, 2)
        response = self.client.post(
            '/api/plan/project-bulk-update/',
            {
                'contract': self.contract.id,
                'effective_date': '2026-01-01',
                'delivery_date': '2026-03-01',
                'quantity_reason': '',
                'items': [{
                    'id': plan.id,
                    'productcategory': self.category.id,
                    'product': self.product1.id,
                    'quantity': 3, 'unit': 1, 'configuration': '',
                }],
                'removed_ids': [],
            },
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('quantity_reason', response.json())
        plan.refresh_from_db()
        self.assertEqual(plan.quantity, 2)

    def test_project_bulk_update_rejects_removing_plan_with_tasks(self):
        plan = self._project_plan(self.product1, 2)
        keep = self._project_plan(self.product2, 1)
        models.ProductionTask.objects.create(
            contract=plan, date=datetime.date(2026, 1, 10),
            productcategory=self.category.name, product=self.product1.model,
            quantity=1, production_man=self.user)
        response = self.client.post(
            '/api/plan/project-bulk-update/',
            {
                'contract': self.contract.id,
                'effective_date': '2026-01-01',
                'delivery_date': '2026-03-01',
                'items': [{
                    'id': keep.id,
                    'productcategory': self.category.id,
                    'product': self.product2.id,
                    'quantity': 1, 'unit': 1, 'configuration': '',
                }],
                'removed_ids': [plan.id],
            },
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('items', response.json())
        plan.refresh_from_db()
        self.assertFalse(plan.is_delete)

    def test_bulk_create_allows_blank_configuration(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [self._item(self.product1, 1, configuration='')],
                }, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        plan = models.Plan.objects.get(contract=self.contract, product=self.product1)
        self.assertEqual(plan.configuration, '')

    def test_project_parameter_defaults_and_feedback_cable(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [self._item(self.product1, 1)],
                    'project_parameters': {
                        'cable_set_count': 2,
                        'cables': [{
                            'cable_type': 'feedback', 'specification': '1.0mm²',
                            'length': '5.00', 'count': 2, 'remark': '',
                        }],
                    },
                }, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7035(偏白)')
        self.assertEqual(parameter.air_condition_direction, 'left')
        self.assertEqual(parameter.water_port_direction, 'left')
        self.assertEqual(parameter.display_mode, 'open')
        self.assertEqual(parameter.display_device, '10inch')
        cable = parameter.cables.get()
        self.assertEqual(cable.cable_type, 'feedback')
        self.assertEqual(cable.get_cable_type_display(), '反馈线')
        self.assertEqual(parameter.cable_set_count, 2)

        plan = models.Plan.objects.get(contract=self.contract, product=self.product1)
        detail = self.client.get('/api/plan/{}/'.format(plan.id), **self.auth)
        parameters = detail.json()['project_parameters']
        self.assertEqual(parameters['cabinet_color_display'], 'RAL7035(偏白)')
        self.assertEqual(parameters['display_mode_display'], '柜门开孔')
        self.assertEqual(parameters['display_device_display'], '10寸触摸屏')
        self.assertEqual(parameters['cables'][0]['cable_type_display'], '反馈线')
        self.assertEqual(parameters['cable_set_count'], 2)

    def test_edit_plan_updates_shared_project_parameters(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [self._item(self.product1, 1), self._item(self.product2, 1)],
                    'project_parameters': self._project_parameters(),
                }, content_type='application/json', **self.auth)

        plan = models.Plan.objects.get(contract=self.contract, product=self.product1)
        payload = self._item(self.product1, 1)
        payload['project_parameters'] = self._project_parameters(
            cabinet_color='RAL7045-灰', cable_set_count=5,
            cables=[
                {'cable_type': 'load', 'specification': '6mm²',
                 'length': '20.00', 'count': 3, 'remark': ''},
            ])
        response = self.client.put(
            '/api/plan/{}/'.format(plan.id), data=payload,
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7045-灰')
        self.assertEqual(parameter.cables.count(), 1)
        self.assertEqual(parameter.cables.first().specification, '6mm²')
        self.assertEqual(parameter.cable_set_count, 5)

        other = models.Plan.objects.get(contract=self.contract, product=self.product2)
        detail = self.client.get('/api/plan/{}/'.format(other.id), **self.auth)
        self.assertEqual(
            detail.json()['project_parameters']['cabinet_color_display'], 'RAL7045-灰')
        self.assertEqual(len(detail.json()['project_parameters']['cables']), 1)

    def test_contract_products_and_project_parameters_endpoint(self):
        models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7035(偏白)',
            air_condition_direction='left', water_port_direction='right')

        products = self.client.get(
            '/api/plan/contract-products/',
            {'contract': self.contract.id}, **self.auth)
        self.assertEqual(products.status_code, 200, products.content)
        self.assertEqual(
            products.json()['project_parameters']['cabinet_color_display'], 'RAL7035(偏白)')

        parameters = self.client.get(
            '/api/plan/project-parameters/',
            {'contract': self.contract.id}, **self.auth)
        self.assertEqual(parameters.status_code, 200, parameters.content)
        self.assertEqual(
            parameters.json()['project_parameters']['water_port_direction_display'], '右侧')

    def test_link_contract_moves_reserve_parameters_to_contract(self):
        item = self._item(self.product1, 1)
        item.pop('contract')
        item['reserve_code_input'] = 'LINK-PARAM-001'
        with self.captureOnCommitCallbacks(execute=True):
            created = self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [item],
                    'project_parameters': self._project_parameters(),
                }, content_type='application/json', **self.auth)
        self.assertEqual(created.status_code, 201, created.content)
        batch = models.ReserveBatch.objects.get(code='LINK-PARAM-001')

        response = self.client.post(
            '/api/plan/link-contract/',
            data={'batch': batch.id, 'contract': self.contract.id},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertIsNone(parameter.reserve_batch_id)
        self.assertEqual(parameter.cabinet_color, 'RAL7035(偏白)')
        self.assertEqual(parameter.cables.count(), 2)
        self.assertFalse(models.PlanProjectParameter.objects.filter(
            reserve_batch=batch).exists())

    def test_link_contract_keeps_reserve_cable_set_count(self):
        models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7035(偏白)')
        item = self._item(self.product1, 1)
        item.pop('contract')
        item['reserve_code_input'] = 'LINK-SET-001'
        with self.captureOnCommitCallbacks(execute=True):
            created = self.client.post(
                '/api/plan/bulk-create/', data={
                    'items': [item],
                    'project_parameters': self._project_parameters(cable_set_count=3),
                }, content_type='application/json', **self.auth)
        self.assertEqual(created.status_code, 201, created.content)
        batch = models.ReserveBatch.objects.get(code='LINK-SET-001')

        response = self.client.post(
            '/api/plan/link-contract/',
            data={'batch': batch.id, 'contract': self.contract.id},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cable_set_count, 3)

    def _remark_plan(self, configuration, product=None, contract=None):
        return models.Plan.objects.create(
            contract=contract or self.contract,
            productcategory=self.category,
            product=product or self.product1,
            quantity=1, unit=1, configuration=configuration,
            production_man=self.user,
            effective_date='2026-01-01', delivery_date='2026-03-01')

    def test_parse_project_parameters_from_remark(self):
        parsed = parse_project_parameters(
            '柜体颜色：RAL7045-灰；空调安装方向：右侧（面向柜体）；'
            '进出水口方向：左侧（面向柜体）；显示方式：柜门不开孔；'
            '显示设备：12寸工控机；线缆配置：负载线 RYJVS-33*2*1.5 '
            '12.5米×2根；通讯线 1.5mm² 8米×1根；总套数：3套')

        self.assertEqual(parsed['cabinet_color'], 'RAL7045-灰')
        self.assertEqual(parsed['air_condition_direction'], 'right')
        self.assertEqual(parsed['water_port_direction'], 'left')
        self.assertEqual(parsed['display_mode'], 'closed')
        self.assertEqual(parsed['display_device'], '12inch')
        self.assertEqual(parsed['cable_set_count'], 3)
        self.assertEqual(len(parsed['cables']), 2)
        self.assertEqual(parsed['cables'][0]['cable_type'], 'load')
        self.assertEqual(parsed['cables'][0]['specification'], 'RYJVS-33*2*1.5')
        self.assertEqual(parsed['cables'][0]['length'], Decimal('12.5'))
        self.assertEqual(parsed['cables'][0]['count'], 2)

    def test_parse_project_parameters_limits_cable_values(self):
        parsed = parse_project_parameters(
            '负载线 {} 5米×2根；总套数：99999套'.format('X' * 80))

        self.assertEqual(len(parsed['cables'][0]['specification']), 50)
        self.assertNotIn('cable_set_count', parsed)

    def test_parse_project_parameters_uses_defaults_for_missing_fields(self):
        self._remark_plan('柜体颜色：RAL7045-灰')

        response = self.client.post(
            '/api/plan/parse-project-parameters/',
            data={}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['created'], 1)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7045-灰')
        self.assertEqual(parameter.air_condition_direction, 'left')
        self.assertEqual(parameter.water_port_direction, 'left')
        self.assertEqual(parameter.display_mode, 'open')
        self.assertEqual(parameter.display_device, '10inch')
        self.assertEqual(parameter.cable_set_count, 1)
        self.assertEqual(parameter.cables.count(), 0)

    def test_parse_project_parameters_creates_defaults_without_remark(self):
        self._remark_plan('')

        response = self.client.post(
            '/api/plan/parse-project-parameters/',
            data={}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['created'], 1)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7035(偏白)')
        self.assertEqual(parameter.air_condition_direction, 'left')
        self.assertEqual(parameter.water_port_direction, 'left')
        self.assertEqual(parameter.display_mode, 'open')
        self.assertEqual(parameter.display_device, '10inch')
        self.assertEqual(parameter.cable_set_count, 1)
        self.assertEqual(parameter.cables.count(), 0)

    def test_parse_project_parameters_merges_plan_remarks(self):
        self._remark_plan(
            '柜体RAL7045；负载线 RYJVS-33*2*1.5 5米×2根')
        self._remark_plan(
            '空调右；通讯线 1.5mm² 8米×1根；总套数：2套',
            product=self.product2)

        response = self.client.post(
            '/api/plan/parse-project-parameters/',
            data={}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7045-灰')
        self.assertEqual(parameter.air_condition_direction, 'right')
        self.assertEqual(parameter.cable_set_count, 2)
        self.assertEqual(parameter.cables.count(), 2)
        self.assertEqual(
            set(parameter.cables.values_list('cable_type', flat=True)),
            {'load', 'communication'})

    def test_parse_project_parameters_keeps_non_default_values(self):
        models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7035(偏白)',
            air_condition_direction='right')
        self._remark_plan('柜体RAL7045；空调左')

        response = self.client.post(
            '/api/plan/parse-project-parameters/',
            data={}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        parameter = models.PlanProjectParameter.objects.get(contract=self.contract)
        self.assertEqual(parameter.cabinet_color, 'RAL7045-灰')
        self.assertEqual(parameter.air_condition_direction, 'right')

    def test_bulk_create_saves_all_products(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/bulk-create/', data={'items': [
                    self._item(self.product1, 2),
                    self._item(self.product2, 1),
                ]}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['count'], 2)
        plans = models.Plan.objects.filter(
            contract=self.contract, is_delete=False).order_by('product__model')
        self.assertEqual(plans.count(), 2)
        self.assertEqual([plan.quantity for plan in plans], [2, 1])

    def test_bulk_create_rolls_back_when_one_item_invalid(self):
        response = self.client.post(
            '/api/plan/bulk-create/', data={'items': [
                self._item(self.product1, 2),
                self._item(self.product2, 0),
            ]}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(models.Plan.objects.filter(
            contract=self.contract, is_delete=False).exists())
