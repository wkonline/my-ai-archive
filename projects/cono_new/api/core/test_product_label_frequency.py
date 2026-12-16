from django.test import TestCase

from cono import models
from cono.tools.product_label import (
    frequency_from_model_code, sync_product_label_frequencies)


class ProductLabelFrequencyTests(TestCase):
    def setUp(self):
        self.warehouse = models.Warehouse.objects.create(
            name='铭牌频率测试仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')

    def _label(self, model_code, frequency):
        product = models.Product.objects.create(
            productcategory=self.category, model=model_code,
            warehouse=self.warehouse)
        return models.ProductLabel.objects.create(
            product=product, power='250', frequency=frequency,
            sup_capacity='330', sup_voltage='3*380', sup_frequency='50',
            sup_current='500', max_in_temp='35', max_pressure='0.6',
            min_flow='70', min_pressure='0.15')

    def test_frequency_from_model_code(self):
        cases = {
            'CNI250PD20PH08': '20',
            'CNI200PD50CL06': '50',
            'CNI80SD10PP01': '10',
            'CNI2-30/60MD20CC03': '20',
            'IP120kW*1N': '',
        }
        for model_code, expected in cases.items():
            self.assertEqual(
                frequency_from_model_code(model_code), expected, model_code)

    def test_sync_updates_only_mismatched_matching_models(self):
        wrong = self._label('CNI250PD20PH08', '50')
        no_match = self._label('IP120kW*1N', '50')
        already_ok = self._label('CNI200PD50CL06', '50')

        updated = sync_product_label_frequencies(models.ProductLabel)

        self.assertEqual(updated, 1)
        wrong.refresh_from_db()
        no_match.refresh_from_db()
        already_ok.refresh_from_db()
        self.assertEqual(wrong.frequency, '20')
        self.assertEqual(no_match.frequency, '50')
        self.assertEqual(already_ok.frequency, '50')
