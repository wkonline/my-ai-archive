from django.test import SimpleTestCase

from api.core.menu_defaults import MENU_COLUMN_DEFAULTS
from cono.tools.auth_profile import MENU_GROUP_ORDER, MENU_GROUPS


class MenuStructureTests(SimpleTestCase):
    def test_shipping_menu_moved(self):
        rows = {row['path']: row for row in MENU_COLUMN_DEFAULTS}
        self.assertNotIn('group:shipping', rows)
        self.assertEqual(
            rows['/shipping-docs']['parent_path'], 'group:production')
        self.assertEqual(rows['/product-label']['parent_path'], 'group:master')

        self.assertNotIn('发货资料', MENU_GROUP_ORDER)
        self.assertIn('发货资料', MENU_GROUPS['生产交付'])
        self.assertIn('产品铭牌', MENU_GROUPS['基础资料'])

    def test_product_category_merged_into_product_management(self):
        rows = {row['path']: row for row in MENU_COLUMN_DEFAULTS}
        self.assertNotIn('/product-category', rows)
        self.assertNotIn('产品分类', MENU_GROUPS['基础资料'])
        self.assertIn('产品管理', MENU_GROUPS['基础资料'])
