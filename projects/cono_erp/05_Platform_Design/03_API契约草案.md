# ERP API 契约草案 v1

配套 `01_总体方案.md` §3。目标：网站（`projects/cono_new`，Django DRF）只需要读这一份文档就能对接，不需要知道金蝶表结构。

---

## 1. 通用约定

| 项 | 约定 |
|---|---|
| 根路径 | `/api/v1` |
| 编码 | UTF-8，`Content-Type: application/json` |
| 认证 | 请求头 `X-API-Key: <key>`；按客户端发放，IP 白名单（NAS 出口 IP） |
| 时间格式 | ISO 8601 带时区，如 `2026-12-31T02:00:00+08:00` |
| 日期格式 | `YYYY-MM-DD` |
| 数值 | **字符串**传递（`"1234.5000000000"`），避免 JSON 浮点丢精度；网站侧用 Decimal 解析 |
| 分页 | `page`（从 1 开始）、`page_size`（默认 100，上限 500）；响应含 `page` 元信息 |
| 排序 | `order_by`，仅允许白名单字段（`code`、`updated_at` 等） |
| 增量拉取 | `updated_since=<ISO8601>`，返回该时间后被同步修改的记录 |
| 缓存 | 单资源支持 `ETag` / `If-None-Match`，命中返回 `304` |
| 版本 | `/api/v1` 冻结；字段只增不改不删；破坏性变更走 `/api/v2` |
| 幂等 | 全部 GET 只读；唯一写接口是管理接口 `POST /sync/run` |

### 1.1 成功响应

```json
{
  "data": [ ... ],
  "page": { "page": 1, "page_size": 100, "total": 2127, "total_pages": 22 },
  "meta": { "generated_at": "2026-12-31T02:05:00+08:00", "synced_at": "2026-12-31T02:00:12+08:00", "schema_version": "1.0" }
}
```

### 1.2 错误响应

```json
{ "error": { "code": "NOT_FOUND", "message": "产品编码不存在", "detail": { "code": "03.001" } } }
```

| HTTP | code | 场景 |
|---|---|---|
| 400 | `INVALID_PARAMETER` | 参数格式错误（如 `updated_since` 非法） |
| 401 | `UNAUTHORIZED` | 缺少或错误 API Key |
| 403 | `FORBIDDEN` | IP 不在白名单 / 无管理权限 |
| 404 | `NOT_FOUND` | 编码不存在 |
| 409 | `SYNC_IN_PROGRESS` | 已有同步在跑，重复触发 |
| 503 | `SOURCE_UNAVAILABLE` | 源库不可达且数据已超期（仅 `/health/deep`） |
| 500 | `INTERNAL_ERROR` | 未预期异常，带 `request_id` |

### 1.3 来源块（每个资源都带）

满足验收项「能够记录数据来源和金蝶原始标识」：

```json
"source": {
  "system": "kingdee_k3",
  "database": "AIS20240315112719",
  "table": "t_ICItemCore",
  "key": "FItemID=1838",
  "rowversion": "0x00000000000E355E",
  "synced_at": "2026-12-31T02:00:12+08:00"
}
```

网站正常业务不使用该块，仅在排障或对账时使用。

---

## 2. 端点清单

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | 进程存活 |
| GET | `/health/deep` | 源库连通 + 各实体同步新鲜度 |
| GET | `/products` | 产品列表（编码、名称、型号、单位、分类） |
| GET | `/products/{code}` | 产品详情（含扩展属性） |
| GET | `/customers` | 客户列表 |
| GET | `/customers/{code}` | 客户详情 |
| GET | `/suppliers` | 供应商列表 |
| GET | `/warehouses` | 仓库列表 |
| GET | `/warehouses/{code}/inventory` | 指定仓库的现存量 |
| GET | `/inventory/current` | 现存量查询 |
| GET | `/inventory/balances` | 库存余额（按年/期间/仓库/产品） |
| GET | `/sales-orders` | 销售订单列表 |
| GET | `/sales-orders/{bill_no}` | 销售订单详情（含明细） |
| GET | `/sync/status` | 各实体最近同步、水位、待处理错误数 |
| POST | `/sync/run` | 手动触发同步（管理 Key） |

---

## 3. 资源定义

> 以下响应示例的字段名与结构是契约，字段值是格式示例（部分取自报告样本），不代表真实业务数据。

### 3.1 产品 `GET /products`

查询参数：`code`（模糊）、`name`（模糊）、`model`（模糊）、`item_class`、`is_deleted`（默认 `false`）、`updated_since`、`page`、`page_size`。

```json
{
  "data": [
    {
      "code": "03.001",
      "name": "感应加热电源",
      "model": "CONO-30KW",
      "full_name": "感应加热电源 CONO-30KW",
      "unit": { "code": "台", "name": "台" },
      "item_class": { "code": "01", "name": "电源类" },
      "parent_code": null,
      "is_deleted": false,
      "updated_at": "2026-12-28T10:12:00+08:00",
      "source": { "system": "kingdee_k3", "table": "t_ICItemCore", "key": "FItemID=1838", "rowversion": "0x00000000000E355E" }
    }
  ],
  "page": { "page": 1, "page_size": 100, "total": 2127, "total_pages": 22 },
  "meta": { "generated_at": "2026-12-31T02:05:00+08:00", "synced_at": "2026-12-31T02:00:12+08:00", "schema_version": "1.0" }
}
```

字段来源：`code←FNumber`、`name←FName`、`model←FModel`、`full_name←FFullName(t_ICItemBase)`、`parent_code←FParentID→FNumber`、`unit←FUnitID→t_MeasureUnit`、`item_class←FParentID→t_ItemClass`。

`GET /products/{code}` 额外返回：

```json
"ext": {
  "sale":   { "for_sale": true, "order_price": "0.0000" },
  "plan":   { "plan_class": null },
  "quality": { },
  "raw":    { "FParentID": "0", "FAuxPropID": "0" }
}
```

`raw` 保留金蝶原始值，用于核对零值语义（`0` 表示未指定，已在上层标准化为 `null`）。

### 3.2 客户 `GET /customers`

参数：`code`、`name`、`updated_since`、`page`。

```json
{
  "code": "005",
  "name": "杭州开兰重工机械有限公司",
  "short_name": "开兰重工",
  "contact": "许建伟",
  "phone": "18969929693",
  "address": "浙江杭州萧山区宁围镇二桥村桥园路10号",
  "tax_number": null,
  "credit_days": null,
  "sale_mode": "1057",
  "department": { "code": "01", "name": "销售部" },
  "employee": null,
  "is_deleted": false,
  "updated_at": "2026-12-20T09:00:00+08:00",
  "source": { "system": "kingdee_k3", "table": "t_Organization", "key": "FItemID=237", "rowversion": "0x00000000000E355E" }
}
```

`sale_mode` 与 `status` 类字段第一阶段**原样返回金蝶码值**，不翻译（业务字典未确认，见总体方案 T4）。API 文档中标注 `"enum_pending": true`。

### 3.3 仓库 `GET /warehouses`

```json
{ "code": "001", "name": "原料仓", "address": "...", "property": "1", "sp_group_code": "01", "is_deleted": false }
```

### 3.4 现存量 `GET /inventory/current`

参数：`warehouse_code`、`product_code`、`batch_no`、`stock_place_code`、`page`。

```json
{
  "warehouse_code": "001",
  "product_code": "03.001",
  "batch_no": "",
  "aux_prop_id": null,
  "stock_place_code": "01",
  "qty": "200.0000000000",
  "updated_at": "2026-12-31T01:55:00+08:00",
  "source": { "system": "kingdee_k3", "table": "ICInventory", "key": "FBrNo=0|FItemID=1838|FAuxPropID=0|FBatchNo=|FStockID=1|FStockPlaceID=0|FKFPeriod=0|FKFDate=" }
}
```

### 3.5 库存余额 `GET /inventory/balances`

参数：`year`（默认当前年）、`period`、`warehouse_code`、`product_code`、`batch_no`、`page`。

```json
{
  "year": 2026, "period": 12,
  "warehouse_code": "001", "product_code": "03.001",
  "batch_no": "", "aux_prop_id": null, "stock_place_code": "01",
  "qty_begin": "0.0000000000", "qty_in": "1200.0000000000",
  "qty_out": "1000.0000000000", "qty_end": "200.0000000000",
  "amount_end": "136.0000000000",
  "source": { "system": "kingdee_k3", "table": "ICInvBal", "key": "FYear=2026|FPeriod=12|FStockID=1|FItemID=1838|FBatchNo=|FBillInterID=0|FStockPlaceID=0|FKFPeriod=0|FKFDate=|FAuxPropID=0|FStockInDate=" }
}
```

`FKFDate`、`FStockInDate` 在源库是 varchar，API 原样透出字符串，不做日期解析。

### 3.6 销售订单 `GET /sales-orders`

参数：`bill_no`、`date_from`、`date_to`、`customer_code`、`status`、`closed`、`updated_since`、`page`。

```json
{
  "bill_no": "XSDD-2026-0012",
  "bill_date": "2026-12-25",
  "customer": { "code": "005", "name": "杭州开兰重工机械有限公司" },
  "department": { "code": "01", "name": "销售部" },
  "employee": { "code": "001", "name": "张三" },
  "currency": { "code": "RMB", "name": "人民币" },
  "exchange_rate": "1.0000000000",
  "status": "1",
  "closed": false,
  "cancelled": false,
  "amount_total": "13600.0000000000",
  "line_count": 9,
  "source": { "system": "kingdee_k3", "table": "SEOrder", "key": "FInterID=1151", "rowversion": "0x00000000000E3A01" }
}
```

`GET /sales-orders/{bill_no}` 追加明细：

```json
"lines": [
  {
    "line_no": 1,
    "product": { "code": "03.001", "name": "感应加热电源", "model": "CONO-30KW" },
    "unit": { "code": "台", "name": "台" },
    "qty": "200.0000000000",
    "price": "0.6017699115",
    "amount": "120.3500000000",
    "tax_rate": "13.0000000000",
    "tax_amount": "15.6500000000",
    "delivery_date": "2026-12-30",
    "batch_no": "",
    "source": { "system": "kingdee_k3", "table": "SEOrderEntry", "key": "FBrNO=0|FInterID=1151|FEntryID=1" }
  }
]
```

明细主键是 **`FBrNO + FInterID + FEntryID` 三列**，`line_no` 取 `FEntryID`。数量金额一律字符串。

### 3.7 同步状态 `GET /sync/status`

```json
{
  "data": [
    {
      "entity": "product",
      "last_run": { "id": 1042, "mode": "incremental", "status": "success", "finished_at": "2026-12-31T02:00:12+08:00" },
      "rows": { "read": 2127, "inserted": 0, "updated": 3, "unchanged": 2124, "deleted": 0 },
      "watermark": "0x00000000000E355E",
      "stale": false,
      "pending_errors": 0
    },
    {
      "entity": "inventory_balance",
      "last_run": { "id": 1043, "mode": "reconcile", "status": "success", "finished_at": "2026-12-31T03:01:40+08:00" },
      "rows": { "read": 150568, "inserted": 0, "updated": 12, "unchanged": 150556, "deleted": 0 },
      "watermark": null,
      "stale": false,
      "pending_errors": 0
    }
  ],
  "meta": { "generated_at": "2026-12-31T03:05:00+08:00", "source_available": true }
}
```

`stale=true` 表示超过该实体的调度周期 2 倍未成功同步。网站应据此提示数据可能不是最新。

### 3.8 手动触发 `POST /sync/run`

```json
{ "entity": "product", "mode": "reconcile" }
```

- `mode`：`incremental` | `full` | `reconcile`
- 需要管理 Key（与业务 Key 分离）
- 已有运行 → `409 SYNC_IN_PROGRESS`
- 返回 `202` + `run_id`，进度查 `/sync/status`

---

## 4. 网站侧对接示例

`cono_new` 只需一个客户端类，不需要 ORM 直连：

```python
import requests
from decimal import Decimal

class ErpClient:
    def __init__(self, base_url, api_key, timeout=10):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers['X-API-Key'] = api_key
        self.timeout = timeout

    def _get(self, path, **params):
        resp = self.session.get(f"{self.base_url}/api/v1{path}", params=params, timeout=self.timeout)
        resp.raise_for_status()
        return resp.json()

    def products(self, updated_since=None, page=1, page_size=100):
        return self._get('/products', updated_since=updated_since, page=page, page_size=page_size)

    def inventory_current(self, warehouse_code=None, product_code=None):
        return self._get('/inventory/current', warehouse_code=warehouse_code, product_code=product_code)

    def sales_order(self, bill_no):
        return self._get(f'/sales-orders/{bill_no}')

    def sync_status(self):
        return self._get('/sync/status')


# 数量金额必须用 Decimal，不要 float
qty = Decimal(row['qty'])
```

对接原则：

1. 网站**只读** ERP API，不写。
2. 网站本地可缓存产品/客户/仓库（变更很少），用 `updated_since` 做增量刷新。
3. 库存与订单**不缓存**，实时查询，并展示 `synced_at` 让用户知道数据截止时间。
4. `stale=true` 时界面提示「ERP 数据同步异常，数据可能不是最新」。

---

## 5. 字段字典（第一阶段）

| 实体 | 字段 | 源字段 | 类型 | 备注 |
|---|---|---|---|---|
| product | code | t_ICItemCore.FNumber | string | 业务唯一键 |
| product | name | t_ICItemCore.FName | string | |
| product | model | t_ICItemCore.FModel | string | 网站 `Product.model` 对应 |
| product | unit | t_ICItemBase.FUnitID → t_MeasureUnit | object | |
| product | item_class | t_ICItemCore.FParentID → t_ItemClass.FItemClassID | object | 关联待验证 |
| customer | code | t_Organization.FNumber | string | |
| customer | name | t_Organization.FName | string | |
| customer | short_name | t_Organization.FShortName | string | |
| customer | contact | t_Organization.FContact | string | |
| customer | phone | t_Organization.FPhone | string | |
| customer | address | t_Organization.FAddress | string | |
| customer | tax_number | t_Organization.FTaxNum | string | 常为空 |
| customer | sale_mode | t_Organization.FSaleMode | string | 码值，待字典 |
| warehouse | code | t_Stock.FNumber | string | |
| warehouse | name | t_Stock.FName | string | |
| inventory_balance | qty_end | ICInvBal.FEndQty | decimal(23,10) | |
| inventory_balance | amount_end | ICInvBal.FEndBal | decimal(23,10) | |
| sales_order | bill_no | SEOrder.FBillNo | string | |
| sales_order | bill_date | SEOrder.FDate | date | |
| sales_order | customer | SEOrder.FCustID → t_Organization | object | 关联待业务确认 |
| sales_order | status | SEOrder.FStatus | string | 码值，待字典 |
| sales_order_line | qty | SEOrderEntry.FQty | decimal(23,10) | |
| sales_order_line | price | SEOrderEntry.FPrice | decimal(23,10) | 不含税单价 |
| sales_order_line | amount | SEOrderEntry.FAmount | decimal(23,10) | 不含税金额 |
| sales_order_line | tax_amount | SEOrderEntry.FTaxAmount | decimal(23,10) | |

---

## 6. 兼容性与演进

- `/api/v1` 上线后**只做加法**：新增字段、新增端点、新增可选参数。
- 字段语义变更（如状态码从码值改为中文）→ 新增字段 `status_label`，旧字段保留。
- 弃用字段先标 `"deprecated": true` 并给出版本，至少保留两个版本周期。
- OpenAPI 文档由 FastAPI 自动生成，路径 `/docs` 与 `/openapi.json`，仅内网可访问。
