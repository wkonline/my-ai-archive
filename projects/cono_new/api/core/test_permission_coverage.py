from django.test import SimpleTestCase
from rest_framework.viewsets import ViewSetMixin

from api.core.views import business, flow, power_model, production, service, system
from cono.tools.auth_profile import all_permission_codes


CRUD_ACTIONS = {'list', 'create', 'retrieve', 'update', 'partial_update', 'destroy'}
WRITE_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}


def _viewsets():
    seen = set()
    for module in (business, service, production, flow, system, power_model):
        for value in vars(module).values():
            if (isinstance(value, type) and value not in seen
                    and issubclass(value, ViewSetMixin)):
                seen.add(value)
                yield value


class PermissionMapCoverageTests(SimpleTestCase):
    def test_every_write_action_has_explicit_codes(self):
        for viewset in _viewsets():
            mapping = getattr(viewset, 'action_permission_codes', None) or {}
            for action in viewset.get_extra_actions():
                if not ({m.upper() for m in action.mapping} & WRITE_METHODS):
                    continue
                self.assertIn(
                    action.__name__, mapping,
                    '{} 的写操作 {} 未声明 action_permission_codes'.format(
                        viewset.__name__, action.__name__))
                # 空列表表示明确公开（如 page_view 埋点），但必须显式声明。
                self.assertIsNotNone(mapping[action.__name__])

    def test_action_maps_only_reference_real_actions(self):
        for viewset in _viewsets():
            mapping = getattr(viewset, 'action_permission_codes', None) or {}
            valid = CRUD_ACTIONS | {
                action.__name__ for action in viewset.get_extra_actions()}
            self.assertEqual(
                set(mapping) - valid, set(),
                '{} 的 action_permission_codes 含无效动作: {}'.format(
                    viewset.__name__, sorted(set(mapping) - valid)))

    def test_action_maps_use_catalog_codes(self):
        known = set(all_permission_codes())
        for viewset in _viewsets():
            mapping = getattr(viewset, 'action_permission_codes', None) or {}
            for action, codes in mapping.items():
                if isinstance(codes, str):
                    codes = [codes]
                unknown = sorted(set(codes or []) - known)
                self.assertEqual(
                    unknown, [],
                    '{} 的 {} 使用了权限目录中不存在的权限码: {}'.format(
                        viewset.__name__, action, unknown))
