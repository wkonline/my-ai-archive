import datetime

from django.test import Client, TestCase

from cono import models


class AccountVaultCategoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='账号密码测试部')
        cls.user = models.User.objects.create(
            username='vault_tester', password='x', role='admin',
            id_number='110101199001010055', phone='13800000000',
            address='测试地址', department=department,
            create_date=datetime.date(2024, 1, 1))

    def setUp(self):
        self.client = Client()
        session = self.client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

    def test_add_form_defaults_to_myself(self):
        response = self.client.get('/account_vault/add/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<select name="category"')
        self.assertContains(response, 'value="myself" selected')
        self.assertContains(response, 'value="cono"')

    def test_add_saves_cono(self):
        response = self.client.post('/account_vault/add/', {
            'category': 'cono',
            'name': '公司平台',
        })
        self.assertRedirects(response, '/account_vault/list/')
        self.assertTrue(models.AccountVault.objects.filter(
            category='cono', name='公司平台').exists())

    def test_legacy_category_stays_selected_on_edit(self):
        row = models.AccountVault.objects.create(category='银行', name='旧平台')
        response = self.client.get('/account_vault/{}/edit/'.format(row.id))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="银行" selected')

    def test_password_is_encrypted_at_rest_and_decrypted_on_read(self):
        row = models.AccountVault.objects.create(
            category='cono', name='加密平台', password='plain-secret')
        row.refresh_from_db()
        self.assertTrue(row.password.startswith('enc:v1:'))
        self.assertNotIn('plain-secret', row.password)

        response = self.client.get(
            '/account_vault/{}/password/'.format(row.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['password'], 'plain-secret')

        form = self.client.get('/account_vault/{}/edit/'.format(row.id))
        self.assertContains(form, 'plain-secret')
