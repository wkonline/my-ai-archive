import datetime

from django.core.management import call_command
from rest_framework.test import APITestCase

from cono import models
from cono.tools.power_model import create_version


class PowerModelBaseSeedTests(APITestCase):
    def test_base_parameters_and_initial_version_are_seeded(self):
        self.assertEqual(models.PowerType.objects.count(), 3)
        self.assertEqual(models.PowerMultiRule.objects.count(), 1)
        self.assertEqual(models.PowerRating.objects.count(), 3)
        self.assertEqual(models.PowerTopology.objects.count(), 5)
        self.assertEqual(models.PowerControlMode.objects.count(), 2)
        self.assertEqual(models.PowerOutputParameter.objects.count(), 2)
        self.assertEqual(models.PowerRegulationMode.objects.count(), 3)
        self.assertEqual(models.PowerModelRule.objects.count(), 10)
        version = models.PowerModelRuleVersion.objects.get(is_current=True)
        self.assertEqual(len(version.rule_snapshot['power_types']), 3)
        self.assertEqual(len(version.rule_snapshot['attachments']), 49)


class PowerModelAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_power_model', verbosity=0)
        department = models.Department.objects.create(title='电源型号测试部')
        cls.user = models.User.objects.create(
            username='power_model_tester', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department, create_date='2026-01-01')
        industry = models.PowerIndustry.objects.get(code='L')
        models.PowerIndustryAttachment.objects.update_or_create(
            industry=industry, code='01',
            defaults={'name': '标准、单工位、触摸屏', 'sort': 1})
        create_version(change_note='测试附件')

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def payload(self, **overrides):
        data = {
            'power_type': 'I',
            'multi_count': 2,
            'rating': '100',
            'topology': 'P',
            'control_mode': 'D',
            'output_value': '50',
            'regulation_mode': 'C',
            'industry': 'L',
            'attachment': '01',
        }
        data.update(overrides)
        return data

    def test_excel_industries_and_attachments_are_seeded(self):
        self.assertEqual(models.PowerIndustry.objects.count(), 10)
        self.assertEqual(models.PowerIndustryAttachment.objects.count(), 49)
        self.assertEqual(
            models.PowerIndustryAttachment.objects.filter(industry__code='H').count(), 19)
        self.assertEqual(
            models.PowerIndustryAttachment.objects.filter(industry__code='L').count(), 12)

    def test_attachment_config_crud(self):
        industry = models.PowerIndustry.objects.get(code='H')
        create = self.client.post(
            '/api/power-model/config/attachments/',
            {'industry': industry.id, 'code': '20', 'name': '测试附件', 'sort': 20, 'is_active': True},
            format='json')
        self.assertEqual(create.status_code, 201)
        attachment_id = create.data['id']

        listed = self.client.get(
            '/api/power-model/config/attachments/',
            {'industry': 'H', 'active': 1, 'page_size': 500})
        self.assertEqual(listed.status_code, 200)
        self.assertIn('20', [row['code'] for row in listed.data['results']])

        update = self.client.put(
            '/api/power-model/config/attachments/{}/'.format(attachment_id),
            {'industry': industry.id, 'code': '20', 'name': '测试附件-修改', 'sort': 20, 'is_active': True},
            format='json')
        self.assertEqual(update.status_code, 200)
        self.assertEqual(update.data['name'], '测试附件-修改')

        delete = self.client.delete(
            '/api/power-model/config/attachments/{}/'.format(attachment_id))
        self.assertEqual(delete.status_code, 204)
        self.assertFalse(models.PowerIndustryAttachment.objects.get(pk=attachment_id).is_active)

    def test_bootstrap_returns_configuration(self):
        response = self.client.get('/api/power-model/bootstrap/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('version', response.data)
        self.assertEqual(len(response.data['power_types']), 3)
        self.assertEqual(len(response.data['rules']), 10)

    def test_preview_formats_one_to_many_and_attachment(self):
        response = self.client.post('/api/power-model/preview/', self.payload(), format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['model_code'], 'CNI2-100PD50CL01')

    def test_preview_omits_one_to_one(self):
        response = self.client.post(
            '/api/power-model/preview/', self.payload(multi_count=1), format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['model_code'], 'CNI100PD50CL01')

    def test_preview_formats_ten_as_two_digits_without_padding(self):
        models.PowerMultiRule.objects.filter(is_active=True).update(digit_length=2, padding_char='0')
        response = self.client.post(
            '/api/power-model/preview/', self.payload(multi_count=10), format='json')
        self.assertEqual(response.status_code, 200)
        self.assertIn('CNI10-', response.data['model_code'])

    def test_rating_and_output_reject_decimals(self):
        for field in ('rating', 'output_value'):
            response = self.client.post(
                '/api/power-model/preview/', self.payload(**{field: '10.5'}), format='json')
            self.assertEqual(response.status_code, 400, field)
            self.assertIn(field, response.data['errors'])

    def test_attachment_must_belong_to_industry(self):
        response = self.client.post(
            '/api/power-model/preview/', self.payload(attachment='13'), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('attachment', response.data['errors'])

    def _create_plan(self, model_code):
        category = models.ProductCategory.objects.create(name='电源-' + model_code)
        warehouse = models.Warehouse.objects.create(name='电源仓库-' + model_code, address='测试地址')
        product = models.Product.objects.create(
            productcategory=category, model=model_code, warehouse=warehouse)
        return models.Plan.objects.create(
            productcategory=category, product=product, quantity=1, unit=1,
            configuration='测试配置', production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 3, 1))

    def test_backfill_from_plans_generates_history(self):
        self._create_plan('CNI2-30/60MD20CC03')
        self._create_plan('CNI12-35PD50C')

        response = self.client.post(
            '/api/power-model/records/backfill-plans/', {}, format='json')

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data['created'], 1)
        self.assertEqual(response.data['existing'], 0)
        self.assertEqual(response.data['unmatched'], ['CNI12-35PD50C'])
        record = models.PowerModelRecord.objects.get(model_code='CNI2-30/60MD20CC03')
        self.assertEqual(record.source, 'plan')
        self.assertEqual(record.industry_code, 'C')
        segments = {item['field_key']: item for item in record.parameter_snapshot['segments']}
        self.assertEqual(segments['multi_count']['code'], '2-')
        self.assertEqual(segments['rating']['code'], '30/60')
        self.assertEqual(segments['attachment']['code'], '03')

        again = self.client.post(
            '/api/power-model/records/backfill-plans/', {}, format='json')
        self.assertEqual(again.status_code, 200, again.content)
        self.assertEqual(again.data['created'], 0)
        self.assertEqual(again.data['existing'], 1)

    def test_record_is_unique(self):
        first = self.client.post('/api/power-model/records/', self.payload(), format='json')
        self.assertEqual(first.status_code, 201)
        second = self.client.post('/api/power-model/records/', self.payload(), format='json')
        self.assertEqual(second.status_code, 409)
        self.assertEqual(models.PowerModelRecord.objects.count(), 1)

    def test_config_save_creates_version_and_delete_disables(self):
        before = models.PowerModelRuleVersion.objects.filter(is_current=True).first()
        response = self.client.post(
            '/api/power-model/config/power-types/',
            {'name': 'SiC电源', 'code': 'S', 'description': '测试', 'sort': 9, 'is_active': True},
            format='json')
        self.assertEqual(response.status_code, 201)
        after = models.PowerModelRuleVersion.objects.filter(is_current=True).first()
        self.assertNotEqual(before.version_no, after.version_no)

        delete = self.client.delete('/api/power-model/config/power-types/{}/'.format(response.data['id']))
        self.assertEqual(delete.status_code, 204)
        self.assertFalse(models.PowerType.objects.get(code='S').is_active)
