# -*- coding: utf-8 -*-
"""数据接口与标准化查询测试。用临时 SQLite 充当平台库，不连金蝶。"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import mapping, query_service  # noqa: E402
from core.store import TargetStore  # noqa: E402

try:
    from fastapi.testclient import TestClient
    from api.main import create_app
except ImportError:  # pragma: no cover
    TestClient = None
    create_app = None

API_KEY = "test-key-123"


def seed(store):
    store.upsert_rows("product", "t_ICItemCore", [
        ("1", {"FItemID": 1, "FNumber": "P001", "FName": "螺母", "FModel": "M8"}, "h1"),
        ("2", {"FItemID": 2, "FNumber": "P002", "FName": "螺栓", "FModel": "M10"}, "h2"),
        ("3", {"FItemID": 3, "FNumber": "P003", "FName": "垫片", "FModel": ""}, "h3"),
    ])
    store.upsert_rows("product", "t_ICItemBase", [
        ("1", {"FItemID": 1, "FUnitID": 10}, "h1"),
        ("2", {"FItemID": 2, "FUnitID": 10}, "h2"),
        ("3", {"FItemID": 3, "FUnitID": 11}, "h3"),
    ])
    store.upsert_rows("customer", "t_Organization", [
        ("100", {"FItemID": 100, "FNumber": "C001", "FName": "甲方公司",
                 "FShortName": "甲方", "FPhone": "010-1"}, "c1"),
        ("101", {"FItemID": 101, "FNumber": "C002", "FName": "乙方公司",
                 "FShortName": "乙方", "FPhone": "010-2"}, "c2"),
    ])
    store.upsert_rows("inventory_current", "ICInventory", [
        ("1|10", {"FItemID": 1, "FStockID": 10, "FQty": 5}, "i1"),
        ("1|11", {"FItemID": 1, "FStockID": 11, "FQty": 7}, "i2"),
        ("2|10", {"FItemID": 2, "FStockID": 10, "FQty": 3}, "i3"),
    ])
    store.upsert_rows("sales_order", "SEOrder", [
        ("0|1001", {"FBrNo": "0", "FInterID": 1001, "FBillNo": "XSDD001",
                    "FDate": "2026-12-30", "FCustID": 100}, "s1"),
        ("0|1002", {"FBrNo": "0", "FInterID": 1002, "FBillNo": "XSDD002",
                    "FDate": "2026-12-31", "FCustID": 101}, "s2"),
    ])
    store.upsert_rows("sales_order_line", "SEOrderEntry", [
        ("0|1001|1", {"FBrNO": "0", "FInterID": 1001, "FEntryID": 1,
                      "FItemID": 1, "FQty": 10, "FPrice": "12.50"}, "l1"),
        ("0|1001|2", {"FBrNO": "0", "FInterID": 1001, "FEntryID": 2,
                      "FItemID": 2, "FQty": 5, "FPrice": "8.00"}, "l2"),
        ("0|1002|1", {"FBrNO": "0", "FInterID": 1002, "FEntryID": 1,
                      "FItemID": 3, "FQty": 2, "FPrice": "1.00"}, "l3"),
    ])


class QueryServiceTest(unittest.TestCase):
    def setUp(self):
        mapping.clear_cache()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = TargetStore("sqlite:///" + self.tmp.name)
        self.store.create_schema()
        seed(self.store)

    def tearDown(self):
        self.store.engine.dispose()
        os.unlink(self.tmp.name)

    def test_products_merge_tables(self):
        page = query_service.list_objects(self.store, "product")
        first = page["items"][0]
        self.assertEqual(first["code"], "P001")
        self.assertEqual(first["name"], "螺母")
        self.assertEqual(first["unit_code"], 10)

    def test_product_search_matches_name(self):
        page = query_service.list_objects(self.store, "product", search="螺栓")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["code"], "P002")

    def test_product_filter_by_code(self):
        page = query_service.list_objects(self.store, "product",
                                          filters={"code": "P003"})
        self.assertEqual(page["total"], 1)

    def test_pagination_slices_items(self):
        page = query_service.list_objects(self.store, "product", page=2, page_size=2)
        self.assertEqual(page["total"], 3)
        self.assertEqual(len(page["items"]), 1)

    def test_unknown_field_is_not_exposed(self):
        item = query_service.list_objects(self.store, "product")["items"][0]
        self.assertNotIn("FName", item)
        self.assertNotIn("null", item)

    def test_source_key_falls_back_when_mapping_yields_none(self):
        # 有些表没有映射到 source_key 的列，合并后该字段是 None，
        # 此时必须用记录主键兜底，否则对外输出 source_key: null
        self.store.upsert_rows("customer", "t_Organization", [
            ("200", {"FNumber": "C009", "FName": "无内码客户"}, "c9")])
        page = query_service.list_objects(self.store, "customer",
                                          filters={"code": "C009"})
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["source_key"], "200")

    def test_get_object_by_source_key(self):
        item = query_service.get_object(self.store, "product", "2")
        self.assertEqual(item["code"], "P002")

    def test_missing_object_raises(self):
        with self.assertRaises(query_service.NotFound):
            query_service.get_object(self.store, "product", "999")

    def test_inventory_filters_by_warehouse(self):
        page = query_service.list_inventory(self.store, warehouse="10")
        self.assertEqual(page["total"], 2)

    def test_inventory_filters_by_item(self):
        page = query_service.list_inventory(self.store, item="1")
        self.assertEqual(page["total"], 2)
        self.assertEqual({item["warehouse_key"] for item in page["items"]},
                         {"10", "11"})

    def test_sales_orders_include_lines(self):
        page = query_service.list_sales_orders(self.store)
        order = [item for item in page["items"]
                 if item["bill_no"] == "XSDD001"][0]
        self.assertEqual(len(order["lines"]), 2)

    def test_sales_orders_sorted_by_date_desc(self):
        page = query_service.list_sales_orders(self.store)
        self.assertEqual(page["items"][0]["bill_no"], "XSDD002")

    def test_sales_orders_filter_by_customer(self):
        page = query_service.list_sales_orders(self.store, customer="100")
        self.assertEqual(page["total"], 1)

    def test_sales_orders_filter_by_date_range(self):
        page = query_service.list_sales_orders(self.store, date_from="2026-12-31")
        self.assertEqual(page["total"], 1)
        self.assertEqual(page["items"][0]["bill_no"], "XSDD002")

    def test_deleted_records_are_hidden(self):
        self.store.mark_deleted("product", "t_ICItemCore", ["3"])
        self.store.mark_deleted("product", "t_ICItemBase", ["3"])
        page = query_service.list_objects(self.store, "product")
        self.assertEqual(page["total"], 2)


@unittest.skipUnless(TestClient, "未安装 fastapi/httpx")
class ApiEndpointTest(unittest.TestCase):
    def setUp(self):
        mapping.clear_cache()
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = TargetStore("sqlite:///" + self.tmp.name)
        self.store.create_schema()
        seed(self.store)
        os.environ["CONO_ERP_TEST_API_KEY"] = API_KEY
        from core.settings import ApiSettings, LogSettings, Settings, \
            SourceSettings, TargetSettings
        settings = Settings(
            source=SourceSettings(server="127.0.0.1", database="NOPE",
                                  driver="No Such Driver", user="reader",
                                  password_env="CONO_ERP_TEST_SOURCE_PWD",
                                  timeout_seconds=1, page_size=10),
            target=TargetSettings(server="127.0.0.1", database="NOPE",
                                  driver="No Such Driver", user="app",
                                  password_env="CONO_ERP_TEST_TARGET_PWD"),
            api=ApiSettings(api_key_env="CONO_ERP_TEST_API_KEY"),
            logging=LogSettings(directory=os.path.join(ROOT, "logs")),
            config_path="<test>",
        )
        self.client = TestClient(create_app(settings, store=self.store))
        self.headers = {"X-API-Key": API_KEY}

    def tearDown(self):
        self.store.engine.dispose()
        os.unlink(self.tmp.name)

    def test_missing_key_is_rejected(self):
        response = self.client.get("/api/v1/products")
        self.assertEqual(response.status_code, 401)

    def test_wrong_key_is_rejected(self):
        response = self.client.get("/api/v1/products",
                                   headers={"X-API-Key": "wrong"})
        self.assertEqual(response.status_code, 401)

    def test_non_ascii_api_key_does_not_crash(self):
        # 密钥配成中文时，比较不能抛 TypeError（否则每个请求都是 500）
        os.environ["CONO_ERP_TEST_API_KEY"] = "接口密钥"
        try:
            response = self.client.get("/api/v1/products",
                                       headers={"X-API-Key": "wrong"})
            self.assertEqual(response.status_code, 401)
        finally:
            os.environ["CONO_ERP_TEST_API_KEY"] = API_KEY

    def test_products_endpoint(self):
        response = self.client.get("/api/v1/products", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 3)
        self.assertEqual(body["items"][0]["code"], "P001")

    def test_product_detail(self):
        response = self.client.get("/api/v1/products/2", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["code"], "P002")

    def test_product_detail_missing(self):
        response = self.client.get("/api/v1/products/999", headers=self.headers)
        self.assertEqual(response.status_code, 404)

    def test_customers_endpoint(self):
        response = self.client.get("/api/v1/customers", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)

    def test_inventory_endpoint_filters(self):
        response = self.client.get("/api/v1/inventory?warehouse=10",
                                   headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)

    def test_sales_orders_endpoint(self):
        response = self.client.get("/api/v1/sales-orders", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["total"], 2)

    def test_page_size_limit_enforced(self):
        response = self.client.get("/api/v1/products?page_size=9999",
                                   headers=self.headers)
        self.assertEqual(response.status_code, 422)

    def test_health_does_not_need_key(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()
