# -*- coding: utf-8 -*-
"""管理界面测试。用临时 SQLite 充当平台库，同步用假回调。"""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.store import TargetStore  # noqa: E402

try:
    from fastapi.testclient import TestClient
    from api.main import _record_failed_run, create_app
    from core.settings import (ApiSettings, LogSettings, Settings,
                               SourceSettings, TargetSettings)
    HAVE_API = True
except ImportError:  # pragma: no cover
    TestClient = create_app = None
    HAVE_API = False

ADMIN_KEY = "admin-test-key"


def make_settings(log_dir):
    return Settings(
        source=SourceSettings(server="127.0.0.1", database="NOPE",
                              driver="No Such Driver", user="cono_erp_reader",
                              password_env="CONO_ERP_TEST_SOURCE_PWD",
                              timeout_seconds=1, page_size=10),
        target=TargetSettings(server="127.0.0.1", database="NOPE",
                              driver="No Such Driver", user="app",
                              password_env="CONO_ERP_TEST_TARGET_PWD"),
        api=ApiSettings(admin_key_env="CONO_ERP_TEST_ADMIN_KEY"),
        logging=LogSettings(directory=log_dir),
        config_path="<test>",
    )


@unittest.skipUnless(HAVE_API and TestClient, "未安装 fastapi/jinja2")
class AdminTest(unittest.TestCase):
    def setUp(self):
        os.environ["CONO_ERP_TEST_ADMIN_KEY"] = ADMIN_KEY
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = TargetStore("sqlite:///" + self.tmp.name)
        self.store.create_schema()
        self.log_dir = tempfile.mkdtemp()
        self.calls = []
        self.client = TestClient(create_app(
            make_settings(self.log_dir), store=self.store,
            sync_runner=lambda entity, mode: self.calls.append((entity, mode))))

    def tearDown(self):
        self.store.engine.dispose()
        os.unlink(self.tmp.name)
        for name in os.listdir(self.log_dir):
            os.unlink(os.path.join(self.log_dir, name))
        os.rmdir(self.log_dir)

    def login(self):
        response = self.client.post("/admin/login", data={"key": ADMIN_KEY},
                                    follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        return response

    def test_anonymous_redirected_to_login(self):
        response = self.client.get("/admin", follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/admin/login")

    def test_login_page_renders(self):
        response = self.client.get("/admin/login")
        self.assertEqual(response.status_code, 200)
        self.assertIn("管理密钥", response.text)

    def test_wrong_key_rejected(self):
        response = self.client.post("/admin/login", data={"key": "nope"})
        self.assertEqual(response.status_code, 401)
        self.assertIn("密钥不正确", response.text)

    def test_login_sets_cookie(self):
        response = self.login()
        self.assertIn("cono_admin", response.cookies)
        # Cookie 里放的是密钥摘要，不是密钥本身
        self.assertNotEqual(response.cookies["cono_admin"], ADMIN_KEY)

    def test_cookie_survives_non_ascii_key(self):
        os.environ["CONO_ERP_TEST_ADMIN_KEY"] = "管理界面密钥"
        try:
            response = self.client.post("/admin/login",
                                        data={"key": "管理界面密钥"},
                                        follow_redirects=False)
            self.assertEqual(response.status_code, 303)
            self.assertTrue(response.cookies["cono_admin"].isascii())
            page = self.client.get("/admin")
            self.assertEqual(page.status_code, 200)
        finally:
            os.environ["CONO_ERP_TEST_ADMIN_KEY"] = ADMIN_KEY

    def test_non_ascii_key_rejects_wrong_input_without_crashing(self):
        # HTTP 头装不下中文，所以中文密钥只走登录页；这里确认输错不会 500
        os.environ["CONO_ERP_TEST_ADMIN_KEY"] = "管理界面密钥"
        try:
            wrong = self.client.post("/admin/login", data={"key": "管理界面密"})
            self.assertEqual(wrong.status_code, 401)
            header = self.client.get("/admin", headers={"X-Admin-Key": "ascii-key"},
                                     follow_redirects=False)
            self.assertEqual(header.status_code, 303)
        finally:
            os.environ["CONO_ERP_TEST_ADMIN_KEY"] = ADMIN_KEY

    def test_header_key_also_accepted(self):
        response = self.client.get("/admin", headers={"X-Admin-Key": ADMIN_KEY})
        self.assertEqual(response.status_code, 200)

    def test_logout_clears_cookie(self):
        self.login()
        self.client.post("/admin/logout", follow_redirects=False)
        response = self.client.get("/admin", follow_redirects=False)
        self.assertEqual(response.status_code, 303)

    def test_dashboard_shows_summary(self):
        self.login()
        response = self.client.get("/admin")
        self.assertEqual(response.status_code, 200)
        self.assertIn("记录总数", response.text)
        self.assertIn("15", response.text)

    def test_sync_page_lists_all_entities(self):
        self.login()
        response = self.client.get("/admin/sync")
        self.assertEqual(response.status_code, 200)
        self.assertIn("产品资料", response.text)
        self.assertIn("销售订单", response.text)
        self.assertIn("未同步", response.text)

    def test_sync_page_shows_success_state(self):
        run_id = self.store.start_run("product", "full")
        self.store.finish_run(run_id, "success", stats={"read": 3})
        self.store.save_state("product", watermark="ABC", mode="full",
                              status="success", success=True)
        self.login()
        response = self.client.get("/admin/sync")
        self.assertIn("成功", response.text)
        self.assertIn("ABC", response.text)

    def test_manual_sync_invokes_runner(self):
        self.login()
        response = self.client.post("/admin/sync/customer",
                                    data={"mode": "full"},
                                    follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertIn("queued=customer", response.headers["location"])
        self.assertEqual(self.calls, [("customer", "full")])

    def test_manual_sync_rejects_unknown_entity(self):
        self.login()
        response = self.client.post("/admin/sync/nope", data={"mode": "auto"})
        self.assertEqual(response.status_code, 404)

    def test_manual_sync_rejects_bad_mode(self):
        self.login()
        response = self.client.post("/admin/sync/product", data={"mode": "fast"})
        self.assertEqual(response.status_code, 422)

    def test_sync_requires_login(self):
        response = self.client.post("/admin/sync/product", data={"mode": "auto"},
                                    follow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertEqual(self.calls, [])

    def test_runs_page_shows_history(self):
        run_id = self.store.start_run("sales_order", "incremental")
        self.store.finish_run(run_id, "failed", error_message="连接超时")
        self.login()
        response = self.client.get("/admin/runs")
        self.assertEqual(response.status_code, 200)
        self.assertIn("sales_order", response.text)
        self.assertIn("连接超时", response.text)

    def test_errors_page_shows_occurred_at(self):
        self.store.record_error("sales_order", "sync", "源库连接超时")
        self.login()
        response = self.client.get("/admin/errors")
        self.assertEqual(response.status_code, 200)
        self.assertIn("源库连接超时", response.text)
        body = response.text.split("<tbody>")[1]
        self.assertRegex(body, r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}")

    def test_logs_page_tails_file(self):
        path = os.path.join(self.log_dir, "erp.log")
        with open(path, "w", encoding="utf-8") as handle:
            for index in range(300):
                handle.write("第 %d 行\n" % index)
        self.login()
        response = self.client.get("/admin/logs?lines=100")
        self.assertEqual(response.status_code, 200)
        self.assertIn("第 299 行", response.text)
        self.assertNotIn("第 100 行", response.text)

    def test_data_page_lists_records(self):
        self.store.upsert_rows("product", "t_ICItemCore", [
            ("1", {"FItemID": 1, "FNumber": "P001", "FName": "螺母"}, "h1")])
        self.login()
        response = self.client.get("/admin/data?entity=product")
        self.assertEqual(response.status_code, 200)
        self.assertIn("P001", response.text)

    def test_data_page_search_filters(self):
        self.store.upsert_rows("product", "t_ICItemCore", [
            ("1", {"FItemID": 1, "FNumber": "P001", "FName": "螺母"}, "h1"),
            ("2", {"FItemID": 2, "FNumber": "P002", "FName": "螺栓"}, "h2")])
        self.login()
        response = self.client.get("/admin/data?entity=product&search=螺栓")
        self.assertIn("P002", response.text)
        self.assertNotIn("P001", response.text)

    def test_data_page_rejects_unknown_entity(self):
        self.login()
        self.assertEqual(self.client.get("/admin/data?entity=nope").status_code, 404)

    def test_mappings_page_shows_fields(self):
        self.login()
        response = self.client.get("/admin/mappings?entity=product")
        self.assertEqual(response.status_code, 200)
        self.assertIn("t_ICItemCore", response.text)
        self.assertIn("FNumber", response.text)

    def test_mappings_page_reports_missing_file(self):
        self.login()
        with mock.patch("api.admin.mapping.load",
                        side_effect=FileNotFoundError("missing")):
            response = self.client.get("/admin/mappings?entity=product")
        self.assertEqual(response.status_code, 200)
        self.assertIn("映射文件", response.text)

    def test_settings_page_hides_passwords(self):
        os.environ["CONO_ERP_TEST_SOURCE_PWD"] = "source-secret"
        os.environ["CONO_ERP_TEST_TARGET_PWD"] = "target-secret"
        self.login()
        response = self.client.get("/admin/settings")
        self.assertEqual(response.status_code, 200)
        self.assertIn("cono_erp_reader", response.text)
        self.assertIn("已设置", response.text)
        self.assertNotIn("source-secret", response.text)
        self.assertNotIn("target-secret", response.text)

    def test_audit_records_login_and_sync(self):
        self.login()
        self.client.post("/admin/sync/product", data={"mode": "full"},
                         follow_redirects=False)
        actions = [item["action"] for item in self.store.recent_audit()]
        self.assertIn("login.ok", actions)
        self.assertIn("sync.trigger", actions)

    def test_failed_login_is_audited(self):
        self.client.post("/admin/login", data={"key": "bad"})
        actions = [item["action"] for item in self.store.recent_audit()]
        self.assertIn("login.failed", actions)

    def test_logs_page_survives_missing_file(self):
        self.login()
        response = self.client.get("/admin/logs")
        self.assertEqual(response.status_code, 200)
        self.assertIn("日志为空", response.text)


@unittest.skipUnless(HAVE_API, "未安装 fastapi")
class FailedRunRecordingTest(unittest.TestCase):
    def test_failure_before_engine_is_recorded(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        store = TargetStore("sqlite:///" + tmp.name)
        store.create_schema()
        try:
            os.environ["CONO_ERP_TEST_TARGET_PWD"] = "x"
            settings = make_settings(tempfile.mkdtemp())
            with mock.patch("api.main.TargetStore", return_value=store):
                _record_failed_run(settings, "product", "full",
                                   RuntimeError("平台库不可用"))
            runs = store.recent_runs(limit=5)
            self.assertEqual(runs[0]["status"], "failed")
            self.assertIn("平台库不可用", runs[0]["error_message"])
            errors = store.recent_errors(limit=5)
            self.assertIn("平台库不可用", errors[0]["message"])
        finally:
            store.engine.dispose()
            os.unlink(tmp.name)


if __name__ == "__main__":
    unittest.main()
