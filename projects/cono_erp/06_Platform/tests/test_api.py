# -*- coding: utf-8 -*-
"""健康检查接口测试。不连真实数据库。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    from fastapi.testclient import TestClient
    from api.main import check_source, create_app  # noqa: E402
    HAVE_FASTAPI = True
except ImportError:  # pragma: no cover
    TestClient = None
    check_source = create_app = None
    HAVE_FASTAPI = False

from core.settings import (ApiSettings, LogSettings, Settings,  # noqa: E402
                           SourceSettings, TargetSettings)


def fake_settings():
    return Settings(
        source=SourceSettings(server="127.0.0.1", database="NOPE",
                              driver="No Such Driver", user="cono_erp_reader",
                              password_env="CONO_ERP_TEST_SOURCE_PWD",
                              timeout_seconds=1, page_size=10),
        target=TargetSettings(server="127.0.0.1", database="NOPE",
                              driver="No Such Driver", user="app",
                              password_env="CONO_ERP_TEST_TARGET_PWD"),
        api=ApiSettings(),
        logging=LogSettings(directory=os.path.join(ROOT, "logs")),
        config_path="<test>",
    )


@unittest.skipUnless(TestClient, "未安装 fastapi/httpx")
@unittest.skipUnless(HAVE_FASTAPI, "未安装 fastapi，跳过接口测试")
class HealthTest(unittest.TestCase):

    def setUp(self):
        os.environ["CONO_ERP_TEST_SOURCE_PWD"] = "x"
        os.environ["CONO_ERP_TEST_TARGET_PWD"] = "x"
        self.addCleanup(os.environ.pop, "CONO_ERP_TEST_SOURCE_PWD", None)
        self.addCleanup(os.environ.pop, "CONO_ERP_TEST_TARGET_PWD", None)

    def test_cors_disabled_by_default(self):
        client = TestClient(create_app(fake_settings()))
        response = client.get("/health", headers={"Origin": "http://192.168.1.50:8080"})
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_cors_headers_when_origin_configured(self):
        settings = fake_settings()
        settings = Settings(source=settings.source, target=settings.target,
                            api=ApiSettings(cors_origins="http://192.168.1.50:8080"),
                            logging=settings.logging,
                            config_path=settings.config_path)
        client = TestClient(create_app(settings))
        response = client.get("/health", headers={"Origin": "http://192.168.1.50:8080"})
        self.assertEqual(response.headers.get("access-control-allow-origin"),
                         "http://192.168.1.50:8080")

    def test_health_ok(self):
        client = TestClient(create_app(None))
        response = client.get("/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("version", body)
        self.assertIn("generated_at", body)

    def test_deep_without_config_reports_not_configured(self):
        client = TestClient(create_app(None))
        response = client.get("/health/deep")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "not_configured")
        self.assertEqual(body["checks"][0]["name"], "config")

    def test_deep_with_unreachable_source_degrades_not_crashes(self):
        client = TestClient(create_app(fake_settings()))
        response = client.get("/health/deep")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "degraded")
        names = {check["name"] for check in body["checks"]}
        self.assertEqual(names, {"source", "target"})
        source = [c for c in body["checks"] if c["name"] == "source"][0]
        self.assertEqual(source["status"], "error")

    def test_check_source_returns_error_dict_on_failure(self):
        check = check_source(fake_settings())
        self.assertEqual(check["status"], "error")
        self.assertIn("message", check["detail"])


if __name__ == "__main__":
    unittest.main()
