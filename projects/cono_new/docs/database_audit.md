# 数据库字段审计与冗余清理建议

- 审计日期：2026-12-10
- 范围：`cono_new` 的 `cono` 与 `core` 两个 app，共 61 张业务表、608 个字段、97 个迁移文件。
- 不在范围：Django 自带的 `auth_*`、`django_*`、`sessions` 表，以及 NAS 上的备份文件。
- 结论：模型与迁移一致（`makemigrations --check` 无变化）；没有发现“完全没用的业务表”。
  真正的冗余集中在 3 类：历史重复列、派生缓存列、业务快照列。

> 重要：老系统 8000 和新 API 8002 共用同一个 MySQL 库。任何 `DROP COLUMN`
> 都会让尚未同步升级的老系统直接 500。六个客户冗余列已完成代码读取切换；
> 迁移 `0081`、`0082` 已于 2026-12-28 分步部署并验证，迁移 `0083`（发货客户）
> 已生成、待部署。当前审计保留 10 组检查。

### 首次生产审计结果（2026-12-10，修复前）

| 检查项 | 不一致数 | 判断与建议 |
| --- | ---: | --- |
| `product_delivery.customer` | 48 | 旧发货导入可能落到默认客户；已改为经 `plan.contract.customer` 读取，迁移 0083 删列 |
| `collection.customer` | 9 | 回款客户应与合同客户一致，可回填 |
| `invoice.customer` | 3 | 发票客户应与合同客户一致，可回填 |
| `contract.quantity` | 1243（旧规则） | 合同产品导入后未回算表头，先 dry-run 再决定 |
| `contract.total_price` | 1253（旧规则） | 同上，涉及财务口径，不能盲改 |
| `contract_product.total_price` | 6 | 行金额与数量×单价不一致，可重算 |
| `service.return_status=2` 但无返件记录 | 627 | 多为老数据只改状态没建返件单，不能自动造假数据 |
| `plan.contract_reserve` | 3 | 旧版备用编号文本，可回填 `reserve_batch.code` |

旧规则把无明细合同的表头也计入，新规则只统计有明细的合同，所以上面 1243/1253
在新命令下会略低；以实际运行为准。

2026-12-10 复核：当时 16 项检查全部为 0，包括历史例外；冗余字段回填和合同汇总修复完成。
六个客户冗余列已按阶段 2 完成代码切换，其中 0081/0082 已删列，0083 待部署；
当前审计保留 10 组检查。

`service.return_status` 的 627 条要业务确认：如果这些是历史“已发货但没登记返件单”，
应保留状态并补业务说明；如果确认是误标，再单独批量改回“未发货”。不要自动创建
`return_product` 假记录。

`db_repair_redundant_fields --only return_status` 默认只处理“有返件记录但全部软删除”
的工单；完全没有返件记录的历史工单必须显式加 `--include-legacy` 才会改。

## 1. 全站字段说明

逐表逐字段的完整清单见 [`database_schema.md`](./database_schema.md)。该文件由命令生成，
模型改动后重新生成即可，不要手工维护：

```bash
cd projects/cono_new
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_schema_doc
```

## 2. 字段命名问题

### 2.1 `contract_id` 指向不同表

这是最容易误读的地方。字段名都叫 `contract`，但外键目标不同：

| 表 | 字段 | 实际指向 | 说明 |
| --- | --- | --- | --- |
| `contract_product` | `contract_id` | `contract.id` | 合同产品明细 |
| `plan` | `contract_id` | `contract.id` | 生产计划挂合同 |
| `production_task` | `contract_id` | `plan.id` | 历史命名，实际是生产计划 |
| `contractfile` | `contract_id` | `plan.id` | 历史命名，旧版合同文件 |
| `product_delivery` | `contract_id` | `plan.id` | 历史命名，一张发货单对应一行计划 |
| `project_workflow` | `contract_id` | `contract.id` | 项目工作流 |
| `project_document` | `contract_id` | `contract.id` | 项目文件索引 |
| `project_folder` | `contract_id` | `contract.id` | 项目目录索引 |

建议后续把 `production_task.contract`、`contractfile.contract`、
`product_delivery.contract` 改名为 `plan`，同时保留旧字段的只读兼容属性。
不要直接改列名，先确认所有客户端和老系统都已切换。

### 2.2 表名风格不统一

| 现状 | 例子 | 建议 |
| --- | --- | --- |
| 单数、无下划线 | `productcategory`、`productlabel`、`contractfile` | 新表统一用 `product_category`、`product_label`、`contract_file` |
| 复数 | `power_types`、`power_ratings`、`power_model_rules` | 业务主表用单数，字典表可保留复数，但要在文档中固定 |
| Django 默认前缀 | `cono_mycompany`、`cono_userlog` | 显式写 `db_table`，避免 app label 变化时表名跟着变 |
| 类名带下划线 | `Contract_Product` | 新代码用 `ContractItem`，旧类名保留别名 |

### 2.3 同义字段名不统一

| 语义 | 现有字段 | 建议 |
| --- | --- | --- |
| 销售/维修类型 | `contract_product.contract_type`、`quotation_item.service_type` | 统一叫 `service_type`，值域都是 `sale/repair` |
| 创建时间 | `create_time`、`create_date`、`created_at`、`timestamp`、`publish_time` | 新表统一 `created_at/updated_at`；旧表不要批量改名 |
| 删除/停用 | `is_delete`、`is_active`、`is_superseded` | 三者语义不同：软删、停用、被换板接替，不要合并 |
| 产品分类 | 字段名 `productcategory`，表名 `productcategory` | 新代码用 `product_category`，旧字段保留 |
| 金额汇总 | `contract.total_price`、`contract_product.total_price`、`quotation.total_amount` | 同一概念跨表命名不一致；不改列，API 可统一输出别名 |

## 3. 冗余字段分级

### 3.1 历史重复列：可以清理，但要等老系统升级

`contract_product.customer`、`service_detail.customer`、`return_product.customer`、
`collection.customer`、`invoice.customer` 已于 2026-12-28 删除；
`product_delivery.customer` 已切换读取，迁移 0083 待部署，详见 5.1。

| 字段 | 应来源于 | 当前谁在用 | 风险 | 建议 |
| --- | --- | --- | --- | --- |
| `plan.contract_reserve` | `reserve_batch.code` | 老系统 8000 的计划表单读写 | 高 | 等老系统下线；先回填 `reserve_batch`，再删列 |
| `plan.completed` | `completed_status == 3` | 老系统列表筛选、分组、首页统计 | 高 | 等老系统改用 `completed_status`；先跑一致性审计 |
| `contractfile` 整表 | `project_document` | 老系统合同文件上传/下载 | 高 | 先完成 `migrate_contract_files`，确认无旧链接后再删表 |

### 3.2 派生缓存列：保留，但必须有重算入口

这些列不是“多余”，而是为了避免每次列表都做聚合。风险是写入路径漏更新后会漂移。

| 字段 | 派生规则 | 重算入口 |
| --- | --- | --- |
| `contract.quantity` | `SUM(contract_product.quantity)` | 合同保存/编辑 |
| `contract.total_price` | `SUM(contract_product.total_price)` | 合同保存/编辑 |
| `contract.payment_completed` | 已回款 >= 合同金额 | `Collection.save()` |
| `contract.invoice_completed` | 已开票 >= 合同金额 | `Invoice.save()` |
| `contract.shipping_completed` | 发货完成或历史合同回填 | 发货流程/回填命令 |
| `quotation.total_amount` | `SUM(quotation_item.amount)` | 报价单保存/编辑 |
| `service.return_status` | 是否存在未删除的 `return_product` | 返件新增/删除 |
| `project_workflow.current_phase` | 阶段节点推导 | 项目进度服务 |
| `project_workflow.status` | 阶段节点推导 | 项目进度服务 |
| `project_workflow.project_number` | 合同号或备用编号 | 项目创建/合同关联 |
| `announcement_attachment.size` | 文件字节数 | 上传时写入 |
| `power_model_record.industry_code` | 生成参数中的行业编码 | 型号生成时写入 |

### 3.3 业务快照列：保留，不要合并

历史单据必须保留下单/发货/寄出那一刻的值，不能实时读主数据：

- `contract_product.productcategory/product`
- `plan.productcategory/product`
- `service.productcategory/product`
- `quotation_item.productcategory/product`
- `production_task.productcategory/product/quantity`
- `product_delivery.productcategory/product`
- `product_delivery.receiver/receiver_phone/receiver_address`
- `flow_out.customer_address/contact_name/contact_phone`
- `flow_return.snapshot_serial/snapshot_model`
- `serial_transition.old_serial/new_serial`
- `power_model_record.parameter_snapshot`
- `plan.industry_attachment_name/industry_attachment_code`

这些字段看起来和主表重复，但删掉会让历史合同、发货单、维修单在客户/产品改名后失真。

### 3.4 二选一外键：不是冗余，是缺约束

以下表都有 `contract` 和 `reserve_batch` 两个可空外键，业务要求二选一：

- `plan`
- `plan_project_parameter`
- `project_workflow`

数据库目前没有 CHECK 约束。建议先跑数据审计，确认没有“两个都空”或“两个都有”的行，
再加 `CheckConstraint`。不要直接改成非空，因为两种业务路径都合法。

### 3.5 两个生命周期标记

| 字段 | 语义 | 是否合并 |
| --- | --- | --- |
| `is_delete` | 软删除，记录不再出现在业务列表 | 保留 |
| `is_active` | 停用/启用，记录仍可查历史 | 保留 |
| `product_archive.is_superseded` | 换板后旧档案被新档案接替 | 保留 |

`ProductArchive` 同时有 `is_delete` 和 `is_active`，但两者不是同一件事：
`is_delete` 会断掉流转历史，所以档案只允许停用。

## 4. 建议的清理顺序

### 阶段 0：先观测（本轮已完成）

- 新增 `db_schema_doc`：从模型生成全站字段说明。
- 新增 `db_redundancy_audit`：只读检查冗余/派生字段是否漂移（当前 10 组）。
- 不新增迁移、不删列。

### 阶段 1：低风险代码收敛

1. `contract_product` 的客户筛选从 `customer` 改为 `contract__customer`。
2. `service_detail`、`return_product` 的客户展示从 `customer` 改为 `service.customer`，
   同时保留 API 的只读 `customer` 别名，避免 iOS/旧客户端立刻断。
3. 合同、报价单保存时继续重算缓存列；补一条审计命令，纳入定时任务。
4. 给 `Plan`、`PlanProjectParameter`、`ProjectWorkflow` 补二选一 CHECK 约束。

### 阶段 2：删低风险重复列（2026-12-28 已完成）

在阶段 1 稳定运行、老系统已同步修改后：

- 删除 `contract_product.customer_id`
- 删除 `service_detail.customer_id`
- 删除 `return_product.customer_id`
- 删除 `collection.customer_id`
- 删除 `invoice.customer_id`
- 删除 `product_delivery.customer_id`（0083，待部署）

迁移：`0081_remove_contract_product_customer_and_more.py`、
`0082_remove_collection_invoice_customer.py` 已部署；
`0083_remove_product_delivery_customer.py` 已生成，待部署。

执行前必须：

```bash
# 生产库备份：用「系统管理 → 数据库管理」创建备份，
# 或执行 python manage.py backup_database
# 审计必须全部为 0
python api/manage.py db_redundancy_audit --fail-on-issues
```

### 阶段 3：老系统下线后清理

- `plan.contract_reserve`：先确认所有计划已关联 `reserve_batch`，再删。
- `plan.completed`：老系统全部改用 `completed_status` 后删。
- `contractfile`：确认 `migrate_contract_files` 已迁移完、旧下载链接不再使用后删表。
- `Customer.contact_person/phone`：确认所有客户都有 `customer_contact` 主联系人后，
  才考虑删；当前仍作为回退值保留。

### 阶段 4：重命名（最后做）

- `production_task.contract` → `plan`
- `contractfile.contract` → `plan`
- `product_delivery.contract` → `plan`
- `Contract_Product` → `ContractItem`
- `contract_type` → `service_type`
- 表名统一：`product_category`、`product_label`、`contract_file`

重命名必须配兼容视图或 API 别名，且老系统和新 API 同时上线，不能单独改一端。

## 5. 索引建议

Django 只为外键和 `unique` 自动建索引。以下查询在数据量上来后会走全表扫描，
建议评估后补复合索引（MySQL `ALTER TABLE ADD INDEX` 会锁表，需在低峰执行）：

| 表 | 建议索引 | 对应查询 |
| --- | --- | --- |
| `contract` | `(is_delete, date)`、`(is_delete, customer_id)` | 合同列表按日期/客户 |
| `collection` | `(is_delete, contract_id)`、`(is_delete, date)` | 回款列表、合同回款汇总 |
| `invoice` | `(is_delete, contract_id)`、`(is_delete, date)` | 发票列表、合同开票汇总 |
| `plan` | `(is_delete, contract_id)`、`(is_delete, reserve_batch_id)`、`(is_delete, completed_status)` | 计划列表、状态统计 |
| `product_delivery` | `(is_delete, date)`、`(is_delete, contract_id)` | 发货流水、年度统计 |
| `service` | `(is_delete, date)`、`(is_delete, customer_id)` | 售后列表 |
| `service_detail` | `(is_delete, repair_date)`、`(is_delete, service_id)` | 维修记录、图表 |
| `return_product` | `(is_delete, date)`、`(is_delete, service_id)` | 返件列表 |
| `quotation` | `(is_delete, date)`、`(is_delete, customer_id)` | 报价单列表 |
| `customer` | `(is_delete, company_name)` | 客户搜索 |
| `announcement` | `(is_active, is_top, publish_time)` | 公告列表 |
| `project_stage` | `(workflow_id, phase)` | 项目进度看板 |
| `power_model_records` | `(industry_code, created_at)` | 型号按行业筛选 |

## 5.1 六个客户冗余列的删除记录

已删除：

- `contract_product.customer`：统一读 `contract.customer`
- `service_detail.customer`：统一读 `service.customer`
- `return_product.customer`：统一读 `service.customer`
- `collection.customer`：统一读 `contract.customer`
- `invoice.customer`：统一读 `contract.customer`
- `product_delivery.customer`：统一读 `plan.contract.customer`

完成顺序：

1. 老模板、老导出、老列表筛选、API 筛选/序列化全部改读父单据客户。
2. 新增测试，故意制造冗余列与父单据不一致，确认列表仍显示/筛选父单据客户。
3. 移除所有写入、表单字段和模型字段。
4. 生成迁移 `0081_remove_contract_product_customer_and_more.py`、
   `0082_remove_collection_invoice_customer.py`、
   `0083_remove_product_delivery_customer.py`。

部署顺序不能反。因为 `sync.sh` 默认会在同步后自动迁移，直接 `all` 会让先升级的一套
提前删列，另一套旧代码仍在写这些列。安全步骤：

```bash
# 1. 备份数据库
# 2. 两套代码都升级到不含冗余字段写入的版本，但先不迁移
SKIP_MIGRATE=1 ./deploy/sync.sh old
SKIP_MIGRATE=1 ./deploy/sync.sh new
# 3. 确认 8000/8002 页面正常后，单独执行迁移删列
./deploy/sync.sh migrate
```

迁移执行后，旧代码如果还读写这些列会直接报错。

客户冗余列已全部切换为读取父单据；`product_delivery.customer` 的删列迁移
`0083` 待按上面的顺序部署。

## 6. 审计命令

```bash
cd projects/cono_new

# 本地临时库首次使用先迁移；线上库已迁移，直接在 cono_api 容器里跑即可
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py migrate --noinput

# 全站字段说明
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_schema_doc

# 冗余字段一致性（人读）
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_redundancy_audit

# 机器读；有问题返回非 0
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_redundancy_audit --json --fail-on-issues

# 修复数据漂移：默认 dry-run，只打印将要修改的行
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields

# 导出全部待修复行，便于逐条核对
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields --json \
  > /tmp/repair.json

# 应用低风险项：备用编号、行金额、项目编号
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields --apply

# 合同汇总金额先导出全部差异，确认财务影响后再 apply
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields \
  --only contract_totals --json > /tmp/contract_totals.json

# 确认后再执行；会同时重算回款/开票完结状态
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields \
  --only contract_totals --apply

# 只修复“有返件记录但全部软删除”的工单，安全
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields \
  --only return_status --apply

# 连“从未有返件记录”的历史工单一起改回未发货；必须业务确认后再加 --include-legacy
env -u LD_LIBRARY_PATH PYTHONPATH=.:api USE_SQLITE=1 \
  CONO_LOCAL_DB_PATH=/tmp/cono-audit.sqlite3 \
  api/.venv/bin/python api/manage.py db_repair_redundant_fields \
  --only return_status --include-legacy --apply
```

当前 10 组检查（`service_return_status_legacy` 是历史例外，不计入 `--fail-on-issues`）：

1. `plan.completed` 与 `completed_status`
2. `contract.quantity` 与明细数量合计（仅统计有明细的合同）
3. `contract.total_price` 与明细金额合计（仅统计有明细的合同）
4. `contract_product.total_price` 与 `quantity * price`
5. `quotation.total_amount` 与明细金额合计
6. 工单已发货但返件记录已全部软删除
7. 工单已发货但从未有返件记录（历史例外，不计入失败）
8. 工单未发货但已有返件记录
9. `plan.contract_reserve` 与 `reserve_batch.code`
10. `project_workflow.project_number` 与合同号

## 7. 本轮变更清单

- 新增 `api/core/management/commands/db_schema_doc.py`
- 新增 `api/core/management/commands/db_redundancy_audit.py`
- 新增 `api/core/management/commands/db_repair_redundant_fields.py`（默认 dry-run）
- 新增 `docs/database_schema.md`（61 张表、609 个字段）
- 新增 `docs/database_audit.md`（本文）
- 新增迁移 `0081_remove_contract_product_customer_and_more.py`（删除三个客户冗余列）、
  `0082_remove_collection_invoice_customer.py`（删除回款/发票客户冗余列）、
  `0083_remove_product_delivery_customer.py`（删除发货客户冗余列）
- 补充 `AuthRole`、`AuthUserProfile`、`UserLog` 的中文字段名，新增迁移
  `cono/0080_alter_authrole_create_time_and_more.py`；只改 Django 元数据，不改列类型。
- 修复合同产品导入后合同表头数量/金额不更新的问题（新旧两套导入都调用
  `Contract.refresh_totals()`）；老版合同产品导入同时补写 `customer_id`。
- 阶段 0/1 未删除生产字段；阶段 2 已按 5.1 完成 6 个客户冗余列的代码切换，
  0081/0082 已删列，0083 待部署；未修改业务数据
