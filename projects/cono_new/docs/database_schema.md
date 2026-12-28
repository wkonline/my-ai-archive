# 全站数据库字段说明

> 本文件由 `python api/manage.py db_schema_doc` 生成，字段以 Django 模型为准。
> 修改模型后请重新生成，不要手工维护字段清单。

- 统计：61 张业务表，614 个字段。

数据库为 MySQL，老系统 8000 与新 API 8002 共用同一套表。
“类型（MySQL 参考）”是 Django 字段在 MySQL 下的常见落库类型；
实际类型以线上 `SHOW CREATE TABLE` 为准。

## 字段约定

- `id`：Django 默认自增主键。
- `create_time` / `update_time` / `is_delete`：继承 `ModelBase` 的表才有的审计字段；
  `is_delete=True` 是软删除，查询必须带 `is_delete=False`。
- 外键列名统一为 `<字段名>_id`；`contract_id` 在不同表里可能指向 `contract` 或 `plan`，
  具体看“约束/索引”列。
- 金额字段是 `decimal`，不要用浮点数做精确比较。

## 组织、账号与权限

### `department` — 部门字典

- 模型：`cono.models.Department`
- 用途：部门字典。只做物理删除，删除前受 user.department 的 PROTECT 约束保护。
- 模型说明：部门表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `title` | `title` | varchar(16) | 否 |  | UNIQUE | 部门 | 部门 |
| `description` | `description` | varchar(128) | 是 |  |  | 部门描述 | 部门描述 |

### `user` — 员工/登录账号主表

- 模型：`cono.models.User`
- 用途：员工/登录账号主表。role 是角色标识，具体权限和栏目在 auth_role / auth_user_profile。
- 模型说明：员工表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `role` | `role` | varchar(32) | 否 | upkeeper |  | 角色 | 角色标识，对应 auth_role.key；不设外键，以支持自定义角色。 |
| `username` | `username` | varchar(16) | 否 |  |  | 用户名 | 用户名 |
| `password` | `password` | varchar(128) | 否 |  |  | 密码 | 密码 |
| `gender` | `gender` | int | 否 | 1 | 可选值: 1/2 | 性别 | 性别 |
| `id_number` | `id_number` | varchar(18) | 否 |  | UNIQUE | 身份证号 | 身份证号 |
| `phone` | `phone` | varchar(11) | 否 |  |  | 手机 | 手机 |
| `address` | `address` | varchar(128) | 否 |  |  | 地址 | 地址 |
| `department` | `department_id` | int（外键） | 否 |  | INDEX；FK→department；on_delete=PROTECT | 部门 | 部门 |
| `create_date` | `create_date` | date | 否 |  |  | 入职时间 | 入职时间 |
| `avatar` | `avatar` | varchar(255) | 是 |  |  | 头像 | 头像 |

### `auth_role` — 网页端可配置角色

- 模型：`cono.models.AuthRole`
- 用途：网页端可配置角色。permissions / menus 存 JSON 编码列表，不在数据库里做多表关联。
- 模型说明：网页端可管理的角色配置

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `key` | `key` | varchar(32) | 否 |  | UNIQUE | 角色标识 | 角色标识 |
| `name` | `name` | varchar(64) | 否 |  |  | 角色名称 | 角色名称 |
| `permissions` | `permissions` | json | 否 | 函数/自动生成 |  | 权限编码 | 权限编码 |
| `menus` | `menus` | json | 否 | 函数/自动生成 |  | 顶部栏目 | 顶部栏目 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `auth_user_profile` — 单个用户相对角色的权限和栏目覆盖

- 模型：`cono.models.AuthUserProfile`
- 用途：单个用户相对角色的权限和栏目覆盖。一个用户最多一行。
- 模型说明：单个用户相对角色的权限/栏目覆盖

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `user` | `user_id` | int（外键） | 否 |  | UNIQUE；FK→user；on_delete=CASCADE | 用户 | 用户 |
| `extra_permissions` | `extra_permissions` | json | 否 | 函数/自动生成 |  | 额外权限 | 额外权限 |
| `denied_permissions` | `denied_permissions` | json | 否 | 函数/自动生成 |  | 禁用权限 | 禁用权限 |
| `menus` | `menus` | json | 否 | 函数/自动生成 |  | 顶部栏目 | 用户级顶部栏目覆盖列表（JSON）。 |
| `menu_customize` | `menu_customize` | tinyint(1) | 否 | False |  | 自定义栏目 | 自定义栏目 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `cono_userlog` — 登录/操作审计日志

- 模型：`cono.models.UserLog`
- 用途：登录/操作审计日志。只追加，不参与业务关联。
- 模型说明：UserLog(id, user, action, ip, timestamp)

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `user` | `user_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 用户 | 用户 |
| `action` | `action` | varchar(255) | 否 |  |  | 操作内容 | 操作内容 |
| `ip` | `ip` | varchar(64) | 否 | 192.168.1.1 |  | IP 地址 | IP 地址 |
| `timestamp` | `timestamp` | datetime(6) | 否 | 自动 |  | 操作时间 | 操作时间 |

### `api_credential` — 外部系统调用 API 的凭证

- 模型：`api.core.models.ApiCredential`
- 用途：外部系统调用 API 的凭证。secret 不应在列表接口返回。
- 模型说明：API 凭证：供外部系统调用接口时使用。 Secret 只用于凭证管理，不在列表中返回；需要查看时走单独的 secret 动作。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `name` | `name` | varchar(100) | 否 |  |  | 名称 | 名称 |
| `app_key` | `app_key` | varchar(64) | 否 |  | UNIQUE | API Key | API Key |
| `app_secret` | `app_secret` | varchar(128) | 否 |  |  | API Secret | API Secret |
| `role` | `role` | varchar(32) | 否 | upkeeper |  | 权限角色 | 调用时按该角色的权限校验，不继承创建人权限 |
| `rate_limit_per_minute` | `rate_limit_per_minute` | int unsigned | 否 | 120 |  | 每分钟限流 | 0 表示不限制；按单个凭证计数 |
| `allowed_ips` | `allowed_ips` | longtext | 否 | '' |  | IP 白名单 | 留空不限制；支持每行或逗号分隔的 IP/CIDR |
| `remark` | `remark` | longtext | 否 | '' |  | 备注 | 备注 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 启用 | 启用 |
| `expires_at` | `expires_at` | datetime(6) | 是 |  |  | 过期时间 | 过期时间 |
| `last_used_at` | `last_used_at` | datetime(6) | 是 |  |  | 最后使用时间 | 最后使用时间 |
| `created_by` | `created_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 创建人 | 创建人 |

### `menu_column` — 网站栏目显示配置

- 模型：`api.core.models.MenuColumn`
- 用途：网站栏目显示配置。path 是稳定标识，title/sort/is_visible 只影响展示。
- 模型说明：网站栏目配置：只覆盖显示名称、同级排序和可见性，路径与权限保持稳定。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `path` | `path` | varchar(100) | 否 |  | UNIQUE | 栏目路径 | 栏目路径 |
| `parent_path` | `parent_path` | varchar(100) | 否 | '' |  | 父栏目路径 | 父栏目路径 |
| `title` | `title` | varchar(50) | 否 |  |  | 栏目名称 | 栏目名称 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_visible` | `is_visible` | tinyint(1) | 否 | True |  | 是否显示 | 是否显示 |

### `system_setting` — 全局单行系统设置，固定主键 id=1

- 模型：`cono.models.SystemSetting`
- 用途：全局单行系统设置，固定主键 id=1。
- 模型说明：系统设置（全局单行配置） 只存全局开关类参数。用固定主键 id=1 保证只有一行： 读取时 get_or_create，保存时 update_or_create，无需额外的单例逻辑。 分页大小放在这里而不是 settings.py，是为了让管理员在页面上改完立即生效， 不必改代码重启服务。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `page_size` | `page_size` | int unsigned | 否 | 50 |  | 列表每页条数 | 新版各列表页默认显示的行数，可被单次请求的 page_size 参数覆盖 |
| `site_title` | `site_title` | varchar(60) | 否 | '' |  | 网站标题 | 浏览器标签页显示的标题，留空则使用默认「科诺智能管理平台」 |
| `maintenance_mode` | `maintenance_mode` | tinyint(1) | 否 | False |  | 维护模式 | 开启后除超级管理员外的用户访问接口会跳转到维护页面 |

## 客户与产品

### `customer` — 客户主表

- 模型：`cono.models.Customer`
- 用途：客户主表。contact_person/phone 是早期单联系人字段，现优先使用 customer_contact。
- 模型说明：客户表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `company_name` | `company_name` | varchar(64) | 否 |  |  | 客户名称 | 客户名称 |
| `contact_person` | `contact_person` | varchar(16) | 是 |  |  | 联系人 | 早期单联系人字段，现作为 customer_contact 为空时的回退值。 |
| `phone` | `phone` | varchar(20) | 是 |  |  | 电话 | 早期单联系电话字段，现作为 customer_contact 为空时的回退值。 |
| `address` | `address` | varchar(128) | 是 |  |  | 地址 | 地址 |
| `saler` | `saler_id` | int（外键） | 否 | 1 | INDEX；FK→user；on_delete=PROTECT | 业务员 | 业务员 |
| `tax_number` | `tax_number` | varchar(32) | 是 |  |  | 税号 | 税号 |
| `bank_account` | `bank_account` | varchar(64) | 是 |  |  | 账号 | 账号 |
| `bank_name` | `bank_name` | varchar(64) | 是 |  |  | 开户行 | 开户行 |
| `bank_code` | `bank_code` | varchar(32) | 是 |  |  | 开户行号 | 开户行号 |

### `customer_contact` — 客户联系人

- 模型：`cono.models.CustomerContact`
- 用途：客户联系人。同一客户可多行，is_primary 标记主联系人。
- 模型说明：客户联系人（一个客户可以有 0 到多个）

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=CASCADE | 客户 | 客户 |
| `name` | `name` | varchar(32) | 否 |  |  | 联系人 | 联系人 |
| `phone` | `phone` | varchar(32) | 是 |  |  | 电话 | 电话 |
| `title` | `title` | varchar(32) | 是 |  |  | 职务 | 职务 |
| `is_primary` | `is_primary` | tinyint(1) | 否 | False |  | 主联系人 | 主联系人 |
| `remark` | `remark` | varchar(128) | 是 |  |  | 备注 | 备注 |

### `warehouse` — 仓库字典

- 模型：`cono.models.Warehouse`
- 用途：仓库字典。只做物理删除。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(32) | 否 |  |  | 仓库名称 | 仓库名称 |
| `address` | `address` | varchar(128) | 否 |  |  | 仓库地址 | 仓库地址 |

### `productcategory` — 产品大类字典，例如感应加热电源、非电源配件

- 模型：`cono.models.ProductCategory`
- 用途：产品大类字典，例如感应加热电源、非电源配件。
- 模型说明：产品名称

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(32) | 否 |  |  | 产品名称 | 产品名称 |
| `description` | `description` | varchar(64) | 是 |  |  | 产品描述 | 产品描述 |

### `product` — 产品型号主表

- 模型：`cono.models.Product`
- 用途：产品型号主表。model 全局唯一，productcategory 决定产品分类。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `productcategory` | `productcategory_id` | int（外键） | 否 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `model` | `model` | varchar(32) | 否 |  | UNIQUE | 产品型号 | 产品型号 |
| `warehouse` | `warehouse_id` | int（外键） | 否 |  | INDEX；FK→warehouse；on_delete=PROTECT | 属于的仓库 | 属于的仓库 |
| `description` | `description` | varchar(128) | 是 |  |  | 产品描述 | 产品描述 |

### `product_image` — 产品图片附件，按产品 ID 分目录存文件

- 模型：`cono.models.ProductImage`
- 用途：产品图片附件，按产品 ID 分目录存文件。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=CASCADE | 产品 | 产品 |
| `image` | `image` | varchar(100) | 否 |  |  | 产品图片 | 产品图片 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 上传时间 | 上传时间 |

### `productlabel` — 产品铭牌默认参数

- 模型：`cono.models.ProductLabel`
- 用途：产品铭牌默认参数。项目铭牌只覆盖功率和频率，其余仍读本表。
- 模型说明：产品标牌

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=PROTECT | 型号 | 型号 |
| `power` | `power` | varchar(20) | 否 |  |  | 电源功率(kW) | 电源功率(kW) |
| `frequency` | `frequency` | varchar(20) | 否 |  |  | 电源频率(kHz) | 电源频率(kHz) |
| `sup_capacity` | `sup_capacity` | varchar(20) | 否 |  |  | 供电容量(kVA) | 供电容量(kVA) |
| `sup_voltage` | `sup_voltage` | varchar(20) | 否 |  |  | 供电电压(V) | 供电电压(V) |
| `sup_frequency` | `sup_frequency` | varchar(20) | 否 |  |  | 供电频率(Hz) | 供电频率(Hz) |
| `sup_current` | `sup_current` | varchar(20) | 否 |  |  | 供电电流(A) | 供电电流(A) |
| `max_in_temp` | `max_in_temp` | varchar(20) | 否 |  |  | 最高进水温度(°C) | 最高进水温度(°C) |
| `max_pressure` | `max_pressure` | varchar(20) | 否 |  |  | 最大压力(MPa) | 最大压力(MPa) |
| `min_flow` | `min_flow` | varchar(20) | 否 |  |  | 最小流量(L/min) | 最小流量(L/min) |
| `min_pressure` | `min_pressure` | varchar(20) | 否 |  |  | 最小压力(MPa) | 最小压力(MPa) |

## 合同、报价、回款与发票

### `contract` — 合同主表

- 模型：`cono.models.Contract`
- 用途：合同主表。quantity / total_price 是合同明细的汇总快照，payment_completed / invoice_completed / shipping_completed 是状态缓存。
- 模型说明：合同跟踪表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `order_number` | `order_number` | int | 否 | 1 |  | 合同号 | 合同号 |
| `date` | `date` | date | 否 |  |  | 日期 | 日期 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 客户名称 |
| `contract_number` | `contract_number` | varchar(20) | 否 |  | UNIQUE | 合同号码 | 合同号码 |
| `quantity` | `quantity` | int | 否 | 1 |  | 合同数量 | 合同明细数量合计，保存合同时由 contract_product 汇总；列表和报表可直接读，明细仍以 contract_product 为准。 |
| `total_price` | `total_price` | decimal(10,2) | 否 | 0.0 |  | 合同金额 | 合同明细金额合计，保存合同时由 contract_product 汇总；回款/开票比例以此为分母。 |
| `payment_completed` | `payment_completed` | tinyint(1) | 否 | False |  | 货款完结状态 | 回款完结缓存：已回款金额 >= 合同金额。由 Collection 保存后重算，不是人工开关。 |
| `invoice_completed` | `invoice_completed` | tinyint(1) | 否 | False |  | 发票完结状态 | 发票完结缓存：已开票金额 >= 合同金额。由 Invoice 保存后重算。 |
| `shipping_completed` | `shipping_completed` | tinyint(1) | 否 | False |  | 发货完结状态 | 发货完结缓存。历史合同没有逐条发货记录时，也用它表示发货已完结。 |
| `attachment` | `attachment` | varchar(100) | 是 |  |  | 合同附件 | 合同附件 |
| `remark` | `remark` | longtext | 是 |  |  | 备注 | 备注 |

### `contract_product` — 合同产品明细

- 模型：`cono.models.Contract_Product`
- 用途：合同产品明细。customer 是历史冗余字段，应与 contract.customer 一致。
- 模型说明：Contract_Product(id, contract, customer, category, product, contract_type, quantity, price, total_price, description)

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `contract` | `contract_id` | int（外键） | 否 |  | INDEX；FK→contract；on_delete=PROTECT | 合同编号 | 合同编号 |
| `customer` | `customer_id` | int（外键） | 否 | 1 | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 历史冗余列。应与 contract.customer_id 一致；新代码查询客户时优先走 contract.customer。 |
| `category` | `category_id` | int（外键） | 否 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=PROTECT | 产品型号 | 产品型号 |
| `contract_type` | `contract_type` | varchar(16) | 否 | sale | 可选值: sale/repair | 合同类型 | 销售服务/维修服务。名称叫 contract_type，值域与 quotation_item.service_type 相同。 |
| `quantity` | `quantity` | int | 否 |  |  | 数量 | 数量 |
| `price` | `price` | decimal(10,2) | 否 |  |  | 产品单价 | 产品单价 |
| `total_price` | `total_price` | decimal(10,2) | 否 |  |  | 产品总价 | 行金额，正常应等于 quantity * price；导入和表单会校验/重算。 |
| `description` | `description` | varchar(128) | 是 |  |  | 备注 | 备注 |

### `quotation` — 产品报价单主表

- 模型：`cono.models.Quotation`
- 用途：产品报价单主表。total_amount 是明细金额汇总快照。
- 模型说明：产品报价单表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `date` | `date` | date | 否 |  |  | 日期 | 日期 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 客户名称 |
| `total_amount` | `total_amount` | decimal(12,2) | 否 | 0 |  | 报价总金额 | 报价总金额 |

### `quotation_item` — 报价单明细

- 模型：`cono.models.QuotationItem`
- 用途：报价单明细。productcategory / product 同时保存，便于历史展示和分类统计。
- 模型说明：产品报价单明细

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `quotation` | `quotation_id` | int（外键） | 否 |  | INDEX；FK→quotation；on_delete=CASCADE | 报价单 | 报价单 |
| `productcategory` | `productcategory_id` | int（外键） | 否 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=PROTECT | 产品型号 | 产品型号 |
| `service_type` | `service_type` | varchar(16) | 否 | sale | 可选值: sale/repair | 服务类型 | 服务类型 |
| `quantity` | `quantity` | int | 否 |  |  | 数量 | 数量 |
| `unit_price` | `unit_price` | decimal(10,2) | 否 |  |  | 单价 | 单价 |
| `amount` | `amount` | decimal(12,2) | 否 |  |  | 金额 | 金额 |
| `remark` | `remark` | varchar(128) | 是 |  |  | 备注 | 备注 |

### `collection` — 合同回款登记

- 模型：`cono.models.Collection`
- 用途：合同回款登记。customer 应与 contract.customer 一致，保存后重算合同回款完结状态。
- 模型说明：回款表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 客户名称 |
| `contract` | `contract_id` | int（外键） | 否 |  | INDEX；FK→contract；on_delete=PROTECT | 合同编号 | 合同编号 |
| `date` | `date` | date | 否 |  |  | 回款日期 | 回款日期 |
| `amount` | `amount` | decimal(10,2) | 否 |  |  | 回款金额 | 回款金额 |
| `collection_method` | `collection_method` | int | 否 | 1 | 可选值: 1/2/3/4/5 | 回款方式 | 回款方式 |

### `invoice` — 合同发票登记

- 模型：`cono.models.Invoice`
- 用途：合同发票登记。customer 应与 contract.customer 一致，保存后重算合同发票完结状态。
- 模型说明：发票登记表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `date` | `date` | date | 否 |  |  | 日期 | 日期 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 客户名称 |
| `contract` | `contract_id` | int（外键） | 否 |  | INDEX；FK→contract；on_delete=PROTECT | 合同编号 | 合同编号 |
| `invoice_number` | `invoice_number` | varchar(20) | 否 |  |  | 发票号码 | 发票号码 |
| `amount` | `amount` | decimal(10,2) | 否 |  |  | 开票金额 | 开票金额 |
| `invoice_man` | `invoice_man_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 开票人 | 开票人 |

## 生产计划与任务

### `reserve_batch` — 备用编号批次

- 模型：`cono.models.ReserveBatch`
- 用途：备用编号批次。合同未签时先用备用编号排产，合同到位后回填 contract。
- 模型说明：备用编号批次 合同还没签下来时先按备用编号排产，一个备用编号对应一批计划行。 合同到位后把 contract 填上，批次下的计划行随之改挂正式合同， code 保留不清空，作为「这批货当初按哪个编号备的」的审计线索。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `code` | `code` | varchar(20) | 否 |  | UNIQUE | 备用编号 | 备用编号 |
| `contract` | `contract_id` | int（外键） | 是 |  | INDEX；FK→contract；on_delete=PROTECT | 关联合同 | 关联合同 |
| `linked_at` | `linked_at` | datetime(6) | 是 |  |  | 关联时间 | 关联时间 |
| `linked_by` | `linked_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=PROTECT | 关联人 | 关联人 |

### `plan` — 生产计划行

- 模型：`cono.models.Plan`
- 用途：生产计划行。一个合同/备用编号可有多行产品；completed_status 是唯一状态来源，completed 是兼容旧系统的布尔缓存。
- 模型说明：生产计划表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 是 |  | INDEX；FK→contract；on_delete=PROTECT | 合同编号 | 合同编号 |
| `reserve_batch` | `reserve_batch_id` | int（外键） | 是 |  | INDEX；FK→reserve_batch；on_delete=PROTECT | 备用编号 | 备用编号 |
| `contract_reserve` | `contract_reserve` | varchar(20) | 是 |  |  | 备用编号 | 旧版备用编号文本列，仅供老系统 8000 读写；新代码使用 reserve_batch.code。 |
| `productcategory` | `productcategory_id` | int（外键） | 否 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=PROTECT | 产品型号 | 产品型号 |
| `quantity` | `quantity` | int | 否 |  |  | 数量 | 数量 |
| `production_man` | `production_man_id` | int（外键） | 否 | 1 | INDEX；FK→user；on_delete=PROTECT | 制单人 | 制单人 |
| `unit` | `unit` | int | 否 | 1 | 可选值: 1/2/3 | 单位 | 单位 |
| `configuration` | `configuration` | longtext | 否 | '' |  | 备注信息 | 备注信息 |
| `industry_attachment_name` | `industry_attachment_name` | varchar(128) | 否 | '' |  | 行业附件名称 | 下单时行业附件名称快照，避免行业附件字典改名影响历史计划。 |
| `industry_attachment_code` | `industry_attachment_code` | varchar(16) | 否 | '' |  | 行业附件编码 | 下单时行业附件编码快照。 |
| `effective_date` | `effective_date` | date | 否 |  |  | 生效日期 | 生效日期 |
| `delivery_date` | `delivery_date` | date | 否 |  |  | 交货日期 | 交货日期 |
| `completed_status` | `completed_status` | int | 否 | 1 | 可选值: 1/2/4/3 | 任务单状态 | 任务单状态唯一来源：1 待排产、2 生产中、4 部分完成、3 已完成。由派单量和发货量推导。 |
| `completed` | `completed` | tinyint(1) | 否 | False |  | 完结状态 | 兼容旧系统的完结布尔值，应与 completed_status=3（已完成）一致；状态唯一来源是 completed_status。 |

### `plan_project_parameter` — 项目级生产参数，一个合同或备用编号一套，项目下多行产品共用

- 模型：`cono.models.PlanProjectParameter`
- 用途：项目级生产参数，一个合同或备用编号一套，项目下多行产品共用。
- 模型说明：生产计划项目参数 柜体颜色、安装方向和线缆按项目保存，不随产品行拆分。 合同与备用编号二选一：有合同时挂合同，无合同时挂备用批次。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 是 |  | UNIQUE；FK→contract；on_delete=PROTECT | 合同编号 | 与 reserve_batch_id 二选一：有正式合同挂合同，无合同挂备用批次。 |
| `reserve_batch` | `reserve_batch_id` | int（外键） | 是 |  | UNIQUE；FK→reserve_batch；on_delete=PROTECT | 备用编号 | 与 contract_id 二选一。 |
| `cabinet_color` | `cabinet_color` | varchar(20) | 否 | '' | 可选值: RAL7035(偏白)/RAL7045-灰 | 电源柜体颜色 | 电源柜体颜色 |
| `air_condition_direction` | `air_condition_direction` | varchar(8) | 否 | '' | 可选值: left/right | 空调在柜体方向（面向柜体） | 空调在柜体方向（面向柜体） |
| `water_port_direction` | `water_port_direction` | varchar(8) | 否 | '' | 可选值: left/right | 电源柜体进出水口方向（面向柜体） | 电源柜体进出水口方向（面向柜体） |
| `display_mode` | `display_mode` | varchar(16) | 否 | '' | 可选值: open/closed | 显示方式 | 显示方式 |
| `display_device` | `display_device` | varchar(16) | 否 | '' | 可选值: 10inch/12inch | 显示设备 | 显示设备 |
| `cable_set_count` | `cable_set_count` | smallint unsigned | 否 | 1 |  | 线缆配置总套数 | 线缆配置总套数 |

### `plan_cable` — 项目线缆配置明细，挂在 plan_project_parameter 下

- 模型：`cono.models.PlanCable`
- 用途：项目线缆配置明细，挂在 plan_project_parameter 下。
- 模型说明：PlanCable(id, create_time, update_time, is_delete, parameter, cable_type, specification, length, count, remark)

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `parameter` | `parameter_id` | int（外键） | 否 |  | INDEX；FK→plan_project_parameter；on_delete=CASCADE | 项目参数 | 项目参数 |
| `cable_type` | `cable_type` | varchar(16) | 否 | load | 可选值: load/communication/feedback | 线缆类型 | 线缆类型 |
| `specification` | `specification` | varchar(50) | 否 | '' |  | 规格 | 规格 |
| `length` | `length` | decimal(8,2) | 否 |  |  | 单根长度(米) | 单根长度(米) |
| `count` | `count` | smallint unsigned | 否 |  |  | 根数 | 根数 |
| `remark` | `remark` | varchar(200) | 否 | '' |  | 备注 | 备注 |

### `plan_quantity_log` — 生产计划数量变更留痕

- 模型：`cono.models.PlanQuantityLog`
- 用途：生产计划数量变更留痕。
- 模型说明：生产计划数量变更记录 计划量可改（客户取消一部分时把计划量调小，状态自然收敛到已完成）， 但每次改动都要留痕，否则等于变相手改状态。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `plan` | `plan_id` | int（外键） | 否 |  | INDEX；FK→plan；on_delete=PROTECT | 生产计划 | 生产计划 |
| `old_quantity` | `old_quantity` | int | 否 |  |  | 原数量 | 原数量 |
| `new_quantity` | `new_quantity` | int | 否 |  |  | 新数量 | 新数量 |
| `reason` | `reason` | varchar(200) | 否 |  |  | 变更原因 | 变更原因 |
| `operator` | `operator_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 操作人 | 操作人 |

### `production_task` — 生产任务单

- 模型：`cono.models.ProductionTask`
- 用途：生产任务单。contract 字段名沿用旧代码，实际指向 plan.id；产品名称/型号/数量是下单时快照。
- 模型说明：ProductionTask(id, create_time, update_time, is_delete, contract, date, productcategory, product, quantity, production_man)

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 否 |  | INDEX；FK→plan；on_delete=PROTECT | 合同编号 | 字段名叫 contract，实际外键指向 plan.id；历史命名，新代码请按生产计划理解。 |
| `date` | `date` | date | 否 |  |  | 日期 | 日期 |
| `productcategory` | `productcategory` | varchar(32) | 是 |  |  | 产品名称 | 下单时产品名称快照。 |
| `product` | `product` | varchar(32) | 是 |  |  | 产品型号 | 下单时产品型号快照。 |
| `quantity` | `quantity` | int | 是 |  |  | 数量 | 下单时数量快照。 |
| `production_man` | `production_man_id` | int（外键） | 否 | 1 | INDEX；FK→user；on_delete=PROTECT | 负责人 | 负责人 |

### `contractfile` — 旧版合同文件表，正在迁移到 project_document

- 模型：`cono.models.ContractFile`
- 用途：旧版合同文件表，正在迁移到 project_document。新功能优先写项目跟踪表。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 否 |  | INDEX；FK→plan；on_delete=PROTECT | 合同编号 | 字段名叫 contract，实际外键指向 plan.id；本表是旧版合同文件表。 |
| `electrical_drawings` | `electrical_drawings` | varchar(100) | 是 |  |  | 电气原理图 | 电气原理图 |
| `instruction` | `instruction` | varchar(100) | 是 |  |  | 说明书 | 说明书 |
| `packing_list` | `packing_list` | varchar(100) | 是 |  |  | 装箱清单 | 装箱清单 |
| `mechanical_drawings` | `mechanical_drawings` | varchar(100) | 是 |  |  | 机械图纸 | 机械图纸 |
| `other_file` | `other_file` | varchar(100) | 是 |  |  | 其他文件 | 其他文件 |

## 发货

### `product_delivery` — 产品发货流水

- 模型：`cono.models.ProductDelivery`
- 用途：产品发货流水。contract 字段名沿用旧代码，实际指向 plan.id；收货信息是发货时快照。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `customer` | `customer_id` | int（外键） | 否 | 1 | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 发货客户冗余列，正常应等于 plan.contract.customer_id；用于列表筛选和按批次分组。 |
| `date` | `date` | date | 否 |  |  | 发货日期 | 发货日期 |
| `contract` | `contract_id` | int（外键） | 否 |  | INDEX；FK→plan；on_delete=PROTECT | 合同编号 | 字段名叫 contract，实际外键指向 plan.id；一张发货单对应一行生产计划。 |
| `productcategory` | `productcategory` | varchar(32) | 是 |  |  | 产品名称 | 发货时产品名称快照，分类后来改名不影响历史单据。 |
| `product` | `product` | varchar(32) | 是 |  |  | 产品型号 | 发货时产品型号快照。 |
| `quantity` | `quantity` | int | 是 |  |  | 数量 | 数量 |
| `delivery_man` | `delivery_man_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 发货人 | 发货人 |
| `receiver` | `receiver` | varchar(32) | 是 |  |  | 收货人 | 收货人快照；为空时前端回退到客户主联系人。 |
| `receiver_phone` | `receiver_phone` | varchar(32) | 是 |  |  | 收货人电话 | 收货电话快照；为空时回退到客户主联系人电话。 |
| `receiver_address` | `receiver_address` | varchar(128) | 是 |  |  | 收货地址 | 收货地址快照；为空时回退到客户地址。 |

## 售后与实物流转

### `service` — 售后服务工单主表

- 模型：`cono.models.Service`
- 用途：售后服务工单主表。一个工单对应一台返修产品，明细在 service_detail。
- 模型说明：服务表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 客户名称 |
| `productcategory` | `productcategory_id` | int（外键） | 否 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=PROTECT | 产品型号 | 产品型号 |
| `service_number` | `service_number` | varchar(20) | 否 |  | UNIQUE | 维修编号 | 维修编号 |
| `product_number` | `product_number` | varchar(64) | 是 |  |  | 产品编号 | 与 product_archive.serial_number 对应，用于把工单和实物档案串起来。 |
| `warranty` | `warranty` | int | 否 | 1 | 可选值: 1/2 | 质保状态 | 质保状态 |
| `warranty_end` | `warranty_end` | int | 否 | 1 | 可选值: 1/2 | 售后完结 | 售后完结 |
| `return_status` | `return_status` | int | 否 | 1 | 可选值: 1/2 | 返件状态 | 返件状态缓存：存在未删除的 return_product 时为已发货。 |
| `date` | `date` | date | 否 |  |  | 接收日期 | 接收日期 |
| `repairman` | `repairman_id` | int（外键） | 否 | 17 | INDEX；FK→user；on_delete=PROTECT | 责任人 | 责任人 |
| `description` | `description` | varchar(128) | 是 |  |  | 备注 | 备注 |

### `service_detail` — 售后维修明细

- 模型：`cono.models.ServiceDetail`
- 用途：售后维修明细。customer 是历史冗余字段，应与 service.customer 一致。
- 模型说明：服务明细表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `customer` | `customer_id` | int（外键） | 否 | 1 | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 历史冗余列。应与 service.customer_id 一致；新代码查询客户时优先走 service.customer。 |
| `service` | `service_id` | int（外键） | 否 |  | INDEX；FK→service；on_delete=PROTECT | 维修编号 | 维修编号 |
| `productcategory` | `productcategory_id` | int（外键） | 是 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `product` | `product_id` | int（外键） | 是 |  | INDEX；FK→product；on_delete=PROTECT | 产品型号 | 产品型号 |
| `repairman` | `repairman_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 维修人 | 维修人 |
| `fault_text` | `fault_text` | longtext | 否 |  |  | 故障现象 | 故障现象 |
| `fault_reason` | `fault_reason` | longtext | 否 |  |  | 故障原因 | 故障原因 |
| `repair_method` | `repair_method` | longtext | 否 |  |  | 维修方法 | 维修方法 |
| `repair_date` | `repair_date` | date | 否 |  |  | 维修完成时间 | 维修完成时间 |

### `return_product` — 售后返件登记

- 模型：`cono.models.ReturnProduct`
- 用途：售后返件登记。customer 是历史冗余字段，应与 service.customer 一致。
- 模型说明：售后返件登记表

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 历史冗余列。应与 service.customer_id 一致；新代码查询客户时优先走 service.customer。 |
| `service` | `service_id` | int（外键） | 否 |  | INDEX；FK→service；on_delete=PROTECT | 维修编号 | 维修编号 |
| `date` | `date` | date | 否 |  |  | 日期 | 日期 |
| `user` | `user_id` | int（外键） | 否 | 17 | INDEX；FK→user；on_delete=PROTECT | 发货人 | 发货人 |
| `remark` | `remark` | longtext | 是 |  |  | 备注 | 备注 |

### `product_archive` — 售后实物档案，按序列号跟踪一块板当前在谁手里

- 模型：`cono.models.ProductArchive`
- 用途：售后实物档案，按序列号跟踪一块板当前在谁手里。
- 模型说明：售后流转 - 产品档案 与售后服务（Service）的区别：Service 是工单视角（修了什么）， 产品档案是实物视角（这块板现在在哪、经谁手）。两者用序列号关联。 档案不提供删除，只能停用：删了会断掉流转历史。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `productcategory` | `productcategory_id` | int（外键） | 否 |  | INDEX；FK→productcategory；on_delete=PROTECT | 产品名称 | 产品名称 |
| `product` | `product_id` | int（外键） | 否 |  | INDEX；FK→product；on_delete=PROTECT | 产品型号 | 产品型号 |
| `serial_number` | `serial_number` | varchar(64) | 否 |  | UNIQUE | 产品序列号 | 产品序列号 |
| `handler` | `handler_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 经手人 | 经手人 |
| `stock_date` | `stock_date` | date | 否 |  |  | 入库日期 | 入库日期 |
| `status` | `status` | int | 否 | 1 | 可选值: 1/2/3/4 | 当前状态 | 当前状态 |
| `location_type` | `location_type` | int | 否 | 1 | 可选值: 1/2 | 所在位置类型 | 所在位置类型 |
| `customer` | `customer_id` | int（外键） | 是 |  | INDEX；FK→customer；on_delete=PROTECT | 客户 | 客户 |
| `is_superseded` | `is_superseded` | tinyint(1) | 否 | False |  | 已被换板接替 | 换板后旧档案置 True，前端置灰，并指向 superseded_by。 |
| `superseded_by` | `superseded_by_id` | int（外键） | 是 |  | INDEX；FK→product_archive；on_delete=SET_NULL | 接替档案 | 接替档案 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 启用 | 停用标记，代替删除；停用后不参与新流转，但保留历史。 |

### `flow_out` — 售后流转-寄出登记

- 模型：`cono.models.FlowOut`
- 用途：售后流转-寄出登记。客户地址/联系人/电话是寄出时快照。
- 模型说明：售后流转 - 寄给客户登记

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `flow_number` | `flow_number` | varchar(32) | 否 |  | UNIQUE | 流转编号 | 流转编号 |
| `archive` | `archive_id` | int（外键） | 否 |  | INDEX；FK→product_archive；on_delete=PROTECT | 产品档案 | 产品档案 |
| `customer` | `customer_id` | int（外键） | 否 |  | INDEX；FK→customer；on_delete=PROTECT | 客户名称 | 客户名称 |
| `customer_address` | `customer_address` | varchar(128) | 是 |  |  | 客户地址 | 客户地址 |
| `contact_name` | `contact_name` | varchar(32) | 是 |  |  | 联系人 | 联系人 |
| `contact_phone` | `contact_phone` | varchar(32) | 是 |  |  | 联系电话 | 联系电话 |
| `ship_date` | `ship_date` | date | 否 |  |  | 寄出日期 | 寄出日期 |
| `express_company` | `express_company` | varchar(64) | 是 |  |  | 快递公司 | 快递公司 |
| `express_number` | `express_number` | varchar(64) | 是 |  |  | 快递单号 | 快递单号 |
| `expected_return_date` | `expected_return_date` | date | 是 |  |  | 预计返回日期 | 预计返回日期 |
| `situation` | `situation` | varchar(255) | 是 |  |  | 情况描述 | 情况描述 |
| `status` | `status` | int | 否 | 1 | 可选值: 1/2 | 流转状态 | 流转状态 |

### `flow_return` — 售后流转-返回登记

- 模型：`cono.models.FlowReturn`
- 用途：售后流转-返回登记。序列号/型号是返回时快照，换板时指向新档案。
- 模型说明：售后流转 - 客户返回登记

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `flow_out` | `flow_out_id` | int（外键） | 否 |  | INDEX；FK→flow_out；on_delete=PROTECT | 流转编号 | 流转编号 |
| `snapshot_serial` | `snapshot_serial` | varchar(64) | 否 |  |  | 序列号快照 | 返回时序列号快照，之后档案换号也不改历史。 |
| `snapshot_model` | `snapshot_model` | varchar(64) | 是 |  |  | 型号快照 | 返回时型号快照。 |
| `actual_return_date` | `actual_return_date` | date | 否 |  |  | 实际返回日期 | 实际返回日期 |
| `is_board_swapped` | `is_board_swapped` | tinyint(1) | 否 | False |  | 是否换板 | 是否换板 |
| `new_archive` | `new_archive_id` | int（外键） | 是 |  | INDEX；FK→product_archive；on_delete=PROTECT | 换板后新档案 | 换板后新档案 |
| `result_status` | `result_status` | int | 否 | 1 | 可选值: 1/2 | 返回后状态 | 返回后状态 |
| `service` | `service_id` | int（外键） | 是 |  | INDEX；FK→service；on_delete=PROTECT | 售后服务单 | 售后服务单 |

### `serial_transition` — 售后换板序列号转换记录

- 模型：`cono.models.SerialTransition`
- 用途：售后换板序列号转换记录。旧/新序列号同时留痕。
- 模型说明：售后流转 - 序列号转换记录

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `old_archive` | `old_archive_id` | int（外键） | 否 |  | INDEX；FK→product_archive；on_delete=PROTECT | 旧档案 | 旧档案 |
| `new_archive` | `new_archive_id` | int（外键） | 否 |  | INDEX；FK→product_archive；on_delete=PROTECT | 新档案 | 新档案 |
| `old_serial` | `old_serial` | varchar(64) | 否 |  |  | 旧序列号 | 旧序列号 |
| `new_serial` | `new_serial` | varchar(64) | 否 |  |  | 新序列号 | 新序列号 |
| `flow_return` | `flow_return_id` | int（外键） | 是 |  | INDEX；FK→flow_return；on_delete=PROTECT | 返回登记 | 返回登记 |
| `operator` | `operator_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 操作人 | 操作人 |
| `date` | `date` | date | 否 |  |  | 转换日期 | 转换日期 |

### `flow_status_log` — 售后实物档案状态变更日志

- 模型：`cono.models.FlowStatusLog`
- 用途：售后实物档案状态变更日志。
- 模型说明：售后流转 - 状态变更日志 现有售后体系的状态变更没有审计，出争议查不到人；所有流转状态变更都写一条。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `archive` | `archive_id` | int（外键） | 否 |  | INDEX；FK→product_archive；on_delete=PROTECT | 产品档案 | 产品档案 |
| `from_status` | `from_status` | int | 是 |  |  | 原状态 | 原状态 |
| `to_status` | `to_status` | int | 否 |  |  | 新状态 | 新状态 |
| `operator` | `operator_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 操作人 | 操作人 |
| `date` | `date` | date | 否 |  |  | 变更日期 | 变更日期 |
| `remark` | `remark` | varchar(128) | 是 |  |  | 备注 | 备注 |

## 项目跟踪与铭牌

### `project_folder` — 项目跟踪表目录索引，共享目录仍是唯一事实来源

- 模型：`api.core.models.ProjectFolder`
- 用途：项目跟踪表目录索引，共享目录仍是唯一事实来源。
- 模型说明：项目跟踪表目录索引：共享目录仍是唯一事实来源，这里只做查询/展示。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 是 |  | INDEX；FK→contract；on_delete=CASCADE | 合同 | 合同 |
| `relative_path` | `relative_path` | varchar(500) | 否 |  | UNIQUE | 相对路径 | 相对路径 |
| `name` | `name` | varchar(200) | 否 |  |  | 名称 | 名称 |
| `parent_path` | `parent_path` | varchar(500) | 否 | '' |  | 父路径 | 父路径 |
| `is_system` | `is_system` | tinyint(1) | 否 | False |  | 系统目录 | 系统目录 |
| `created_by` | `created_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 创建人 | 创建人 |

### `project_document` — 项目跟踪表文件索引

- 模型：`api.core.models.ProjectDocument`
- 用途：项目跟踪表文件索引。relative_path 唯一，folder 只用于加速目录查询。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 是 |  | INDEX；FK→contract；on_delete=CASCADE | 合同 | 合同 |
| `folder` | `folder_id` | int（外键） | 是 |  | INDEX；FK→project_folder；on_delete=SET_NULL | 所在目录 | 所在目录索引；relative_path 才是文件唯一标识。 |
| `relative_path` | `relative_path` | varchar(500) | 否 |  | UNIQUE | 相对路径 | 相对路径 |
| `filename` | `filename` | varchar(255) | 否 |  |  | 文件名 | 文件名 |
| `size` | `size` | bigint | 否 | 0 |  | 大小 | 大小 |
| `mtime` | `mtime` | datetime(6) | 是 |  |  | 文件修改时间 | 文件修改时间 |
| `sha256` | `sha256` | varchar(64) | 否 | '' |  | SHA256 | 文件内容哈希，用于扫描时判断是否变更。 |
| `source` | `source` | varchar(16) | 否 | scan | 可选值: web/scan | 来源 | 来源 |
| `uploaded_by` | `uploaded_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 上传人 | 上传人 |
| `missing` | `missing` | tinyint(1) | 否 | False |  | 文件缺失 | 文件缺失 |

### `project_workflow` — 项目级生产交付工作流根表

- 模型：`api.core.models.ProjectWorkflow`
- 用途：项目级生产交付工作流根表。一个合同或备用编号一条。
- 模型说明：项目级生产交付工作流。 一个合同或备用编号一条。项目进度以本表为根，阶段明细见 ProjectStage。 产品级节点通过 ProjectStage.plan 关联到具体生产计划。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `contract` | `contract_id` | int（外键） | 是 |  | INDEX；FK→contract；on_delete=CASCADE | 合同 | 合同 |
| `reserve_batch` | `reserve_batch_id` | int（外键） | 是 |  | INDEX；FK→reserve_batch；on_delete=CASCADE | 备用编号 | 备用编号 |
| `project_number` | `project_number` | varchar(32) | 否 | '' |  | 项目编号 | 项目编号快照，正常等于 contract.contract_number 或 reserve_batch.code。 |
| `current_phase` | `current_phase` | varchar(16) | 否 | plan |  | 当前阶段 | 当前阶段缓存，阶段明细以 project_stage 为准。 |
| `status` | `status` | varchar(16) | 否 | active |  | 项目状态 | 项目状态缓存（active/completed 等），用于列表筛选。 |
| `owner` | `owner_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 项目负责人 | 项目负责人 |
| `planned_delivery` | `planned_delivery` | date | 是 |  |  | 计划交期 | 计划交期 |
| `actual_delivery` | `actual_delivery` | date | 是 |  |  | 实际发货日期 | 实际发货日期 |
| `remark` | `remark` | longtext | 否 | '' |  | 备注 | 备注 |

### `project_stage` — 项目阶段节点

- 模型：`api.core.models.ProjectStage`
- 用途：项目阶段节点。scope_key=project 是项目共享节点，plan:<id> 是产品级节点。
- 模型说明：项目进度阶段。 scope_key 为 project 时是项目共享节点（图纸、BOM、采购等）； 为 plan:<id> 时是产品级节点（主任务、铭牌、发货等）。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `workflow` | `workflow_id` | int（外键） | 否 |  | INDEX；FK→project_workflow；on_delete=CASCADE | 项目工作流 | 项目工作流 |
| `plan` | `plan_id` | int（外键） | 是 |  | INDEX；FK→plan；on_delete=CASCADE | 生产计划 | 生产计划 |
| `scope_key` | `scope_key` | varchar(64) | 否 | project |  | 作用域 | 作用域 |
| `phase` | `phase` | varchar(16) | 否 |  | 可选值: plan/preparation/purchase/production/packaging/shipping | 阶段 | 阶段 |
| `code` | `code` | varchar(32) | 否 |  |  | 节点编码 | 节点编码 |
| `label` | `label` | varchar(32) | 否 |  |  | 节点名称 | 节点名称 |
| `status` | `status` | varchar(16) | 否 | pending | 可选值: pending/in_progress/done/blocked/skipped | 状态 | 状态 |
| `planned_date` | `planned_date` | date | 是 |  |  | 计划日期 | 计划日期 |
| `actual_date` | `actual_date` | date | 是 |  |  | 实际日期 | 实际日期 |
| `owner` | `owner_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 责任人 | 责任人 |
| `confirmed_by` | `confirmed_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 确认人 | 确认人 |
| `confirmed_at` | `confirmed_at` | datetime(6) | 是 |  |  | 确认时间 | 确认时间 |
| `source` | `source` | varchar(16) | 否 | auto | 可选值: auto/manual/backfill | 来源 | 来源 |
| `block_reason` | `block_reason` | varchar(200) | 否 | '' |  | 阻塞原因 | 阻塞原因 |
| `remark` | `remark` | longtext | 否 | '' |  | 备注 | 备注 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |

**表级约束/索引**

- UNIQUE (workflow, scope_key, code)

### `project_stage_log` — 项目阶段状态变更日志

- 模型：`api.core.models.ProjectStageLog`
- 用途：项目阶段状态变更日志。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `workflow` | `workflow_id` | int（外键） | 否 |  | INDEX；FK→project_workflow；on_delete=CASCADE | 项目工作流 | 项目工作流 |
| `stage` | `stage_id` | int（外键） | 是 |  | INDEX；FK→project_stage；on_delete=CASCADE | 项目阶段 | 项目阶段 |
| `from_status` | `from_status` | varchar(16) | 否 | '' |  | 原状态 | 原状态 |
| `to_status` | `to_status` | varchar(16) | 否 | '' |  | 新状态 | 新状态 |
| `operator` | `operator_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=SET_NULL | 操作人 | 操作人 |
| `note` | `note` | longtext | 否 | '' |  | 说明 | 说明 |

### `project_nameplate` — 项目铭牌

- 模型：`api.core.models.ProjectNameplate`
- 用途：项目铭牌。只覆盖电源功率、频率、订单号、出厂日期和正文，其余参数实时读 productlabel。
- 模型说明：项目铭牌：记录某个项目产品的铭牌内容。 电源功率和电源频率允许按项目覆盖，保存在本表；其余参数仍实时从 ProductLabel 读取，不复制到本表。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `plan` | `plan_id` | int（外键） | 否 |  | INDEX；FK→plan；on_delete=PROTECT | 项目产品 | 项目产品 |
| `content` | `content` | longtext | 否 | '' |  | 铭牌内容 | 铭牌内容 |
| `order_number` | `order_number` | varchar(50) | 否 | '' |  | 订单号 | 订单号 |
| `power` | `power` | varchar(20) | 否 | '' |  | 电源功率(kW) | 电源功率(kW) |
| `frequency` | `frequency` | varchar(20) | 否 | '' |  | 电源频率(kHz) | 电源频率(kHz) |
| `factory_date` | `factory_date` | date | 是 |  |  | 出厂日期 | 出厂日期 |

## 公告、公司与账号备忘

### `announcement` — 系统公告/通知主表

- 模型：`cono.models.Announcement`
- 用途：系统公告/通知主表。下架用 is_active，不删数据。
- 模型说明：系统公告 / 通知 未读状态按人记录（见 AnnouncementRead），因此公告本身不存已读信息。 下架用 is_active，不删数据：删了会把所有人的已读记录一起带走。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `title` | `title` | varchar(128) | 否 |  |  | 标题 | 标题 |
| `content` | `content` | longtext | 否 |  |  | 内容 | 内容 |
| `kind` | `kind` | int | 否 | 1 | 可选值: 1/2 | 类型 | 类型 |
| `is_top` | `is_top` | tinyint(1) | 否 | False |  | 置顶 | 置顶 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 已发布 | 已发布 |
| `publisher` | `publisher_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=PROTECT | 发布人 | 发布人 |
| `publish_time` | `publish_time` | datetime(6) | 否 | 自动 |  | 发布时间 | 发布时间 |

### `announcement_attachment` — 公告附件

- 模型：`cono.models.AnnouncementAttachment`
- 用途：公告附件。token 是下载地址唯一标识，允许先上传后绑定公告。
- 模型说明：公告附件 token 是下载地址的唯一标识：公告还没保存（id 尚不存在）时就要能把附件传 上去并插入正文链接，所以下载地址不能依赖 announcement_id。附件先以 announcement=None 落库，公告保存时再回填。 announcement 为空且超过一天未绑定，视为用户放弃的草稿附件，由清理命令删除。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `token` | `token` | char(32) | 否 | 函数/自动生成 | UNIQUE | 下载标识 | 下载标识 |
| `announcement` | `announcement_id` | int（外键） | 是 |  | INDEX；FK→announcement；on_delete=CASCADE | 公告 | 公告 |
| `file` | `file` | varchar(100) | 否 |  |  | 附件 | 附件 |
| `name` | `name` | varchar(255) | 否 | '' |  | 显示名称 | 显示名称 |
| `size` | `size` | bigint | 否 | 0 |  | 字节数 | 上传时记录的文件字节数，避免每次下载都读磁盘。 |
| `download_count` | `download_count` | int | 否 | 0 |  | 下载次数 | 下载次数 |

### `announcement_read` — 公告已读记录，一条 = 某用户读过某公告

- 模型：`cono.models.AnnouncementRead`
- 用途：公告已读记录，一条 = 某用户读过某公告。
- 模型说明：公告已读记录：一条 = 某用户读过某公告

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `announcement` | `announcement_id` | int（外键） | 否 |  | INDEX；FK→announcement；on_delete=CASCADE | 公告 | 公告 |
| `user` | `user_id` | int（外键） | 否 |  | INDEX；FK→user；on_delete=CASCADE | 用户 | 用户 |
| `read_time` | `read_time` | datetime(6) | 否 | 自动 |  | 阅读时间 | 阅读时间 |

**表级约束/索引**

- UNIQUE (announcement, user)

### `account_vault` — 平台账号密码备忘

- 模型：`cono.models.AccountVault`
- 用途：平台账号密码备忘。category 内置 myself/cono，历史自由文本继续兼容。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |
| `is_delete` | `is_delete` | tinyint(1) | 否 | False |  | 是否删除 | 是否删除 |
| `category` | `category` | varchar(32) | 是 |  |  | 分类 | 分类 |
| `name` | `name` | varchar(64) | 否 |  |  | 平台名称 | 平台名称 |
| `url` | `url` | varchar(255) | 是 |  |  | 网址 | 网址 |
| `account` | `account` | varchar(128) | 是 |  |  | 登录账号 | 登录账号 |
| `password` | `password` | varchar(128) | 是 |  |  | 登录密码 | 登录密码 |
| `remark` | `remark` | longtext | 是 |  |  | 备注 | 备注 |

### `cono_mycompany` — 公司抬头信息，用于合同/单据打印

- 模型：`cono.models.MyCompany`
- 用途：公司抬头信息，用于合同/单据打印。
- 模型说明：公司信息

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `company_name` | `company_name` | varchar(32) | 否 |  |  | 公司名称 | 公司名称 |
| `company_tax_number` | `company_tax_number` | varchar(32) | 否 |  |  | 公司税号 | 公司税号 |
| `company_bank_account` | `company_bank_account` | varchar(32) | 否 |  |  | 银行账号 | 银行账号 |
| `company_bank` | `company_bank` | varchar(32) | 否 |  |  | 开户行 | 开户行 |
| `company_bank_code` | `company_bank_code` | varchar(32) | 否 |  |  | 银行行号 | 银行行号 |
| `company_address` | `company_address` | varchar(128) | 否 |  |  | 公司地址 | 公司地址 |
| `company_phone` | `company_phone` | varchar(32) | 否 |  |  | 公司电话 | 公司电话 |
| `company_fax` | `company_fax` | varchar(32) | 否 |  |  | 公司传真 | 公司传真 |
| `company_email` | `company_email` | varchar(32) | 否 |  |  | 公司邮箱 | 公司邮箱 |
| `company_website` | `company_website` | varchar(32) | 否 |  |  | 公司网址 | 公司网址 |

## 电源型号选型

### `power_types` — 电源类型字典，例如 IGBT 电源

- 模型：`cono.models.PowerType`
- 用途：电源类型字典，例如 IGBT 电源。
- 模型说明：电源类型，如 IGBT 电源。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 名称 | 名称 |
| `code` | `code` | varchar(16) | 否 |  | UNIQUE | 编码 | 编码 |
| `description` | `description` | varchar(255) | 是 |  |  | 描述 | 描述 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_multi_rules` — 一拖多数量编码规则

- 模型：`cono.models.PowerMultiRule`
- 用途：一拖多数量编码规则。
- 模型说明：一拖多数量格式规则。数量为 1 时可省略整段。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 名称 | 名称 |
| `code_format` | `code_format` | varchar(32) | 否 | {count}- |  | 编码格式 | 编码格式 |
| `min_count` | `min_count` | smallint unsigned | 否 | 2 |  | 最小数量 | 最小数量 |
| `max_count` | `max_count` | smallint unsigned | 否 | 99 |  | 最大数量 | 最大数量 |
| `digit_length` | `digit_length` | smallint unsigned | 否 | 0 |  | 固定位数 | 0 表示不补零 |
| `padding_char` | `padding_char` | varchar(1) | 否 | '' |  | 补位字符 | 补位字符 |
| `omit_when_one` | `omit_when_one` | tinyint(1) | 否 | True |  | 一拖一时省略 | 一拖一时省略 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_ratings` — 额定功率字典

- 模型：`cono.models.PowerRating`
- 用途：额定功率字典。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 功率名称 | 功率名称 |
| `code` | `code` | varchar(32) | 否 |  | UNIQUE | 编码 | 编码 |
| `unit` | `unit` | varchar(16) | 否 | kW |  | 单位 | 单位 |
| `allow_custom` | `allow_custom` | tinyint(1) | 否 | True |  | 是否允许自定义 | 是否允许自定义 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_topologies` — 拓扑结构字典，例如并联、串联、直流

- 模型：`cono.models.PowerTopology`
- 用途：拓扑结构字典，例如并联、串联、直流。
- 模型说明：拓扑结构，如并联、串联、直流。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 名称 | 名称 |
| `code` | `code` | varchar(16) | 否 |  | UNIQUE | 编码 | 编码 |
| `description` | `description` | varchar(255) | 是 |  |  | 描述 | 描述 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_control_modes` — 控制方式字典，A=模拟控制，D=数字控制

- 模型：`cono.models.PowerControlMode`
- 用途：控制方式字典，A=模拟控制，D=数字控制。
- 模型说明：控制方式，A=模拟控制，D=数字控制。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 名称 | 名称 |
| `code` | `code` | varchar(16) | 否 |  | UNIQUE | 编码 | 编码 |
| `description` | `description` | varchar(255) | 是 |  |  | 描述 | 描述 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_output_parameters` — 输出参数说明字典（最高频率/最大电流等）

- 模型：`cono.models.PowerOutputParameter`
- 用途：输出参数说明字典（最高频率/最大电流等）。
- 模型说明：最高频率/最大电流参数说明；50 只是示例值，不落库。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `parameter_type` | `parameter_type` | varchar(16) | 否 |  | 可选值: frequency/current | 参数类型 | 参数类型 |
| `name` | `name` | varchar(64) | 否 |  |  | 参数名称 | 参数名称 |
| `unit` | `unit` | varchar(16) | 否 |  |  | 单位 | 单位 |
| `allow_custom` | `allow_custom` | tinyint(1) | 否 | True |  | 是否允许自定义 | 是否允许自定义 |
| `description` | `description` | varchar(255) | 是 |  |  | 说明 | 说明 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_regulation_modes` — 调功方式字典，C=斩波，P=相控，I=逆变

- 模型：`cono.models.PowerRegulationMode`
- 用途：调功方式字典，C=斩波，P=相控，I=逆变。
- 模型说明：调功方式，C=斩波，P=相控，I=逆变。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 名称 | 名称 |
| `code` | `code` | varchar(16) | 否 |  | UNIQUE | 编码 | 编码 |
| `description` | `description` | varchar(255) | 是 |  |  | 描述 | 描述 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_industries` — 应用行业字典

- 模型：`cono.models.PowerIndustry`
- 用途：应用行业字典。
- 模型说明：应用行业。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `name` | `name` | varchar(64) | 否 |  |  | 行业名称 | 行业名称 |
| `code` | `code` | varchar(16) | 否 |  | UNIQUE | 行业编码 | 行业编码 |
| `description` | `description` | varchar(255) | 是 |  |  | 说明 | 说明 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_industry_attachments` — 行业附件编码字典，同一行业下 code 唯一

- 模型：`cono.models.PowerIndustryAttachment`
- 用途：行业附件编码字典，同一行业下 code 唯一。
- 模型说明：行业附件编码。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `industry` | `industry_id` | int（外键） | 否 |  | INDEX；FK→power_industries；on_delete=PROTECT | 所属行业 | 所属行业 |
| `code` | `code` | varchar(2) | 否 |  |  | 附件编码 | 附件编码 |
| `name` | `name` | varchar(128) | 否 |  |  | 附件名称 | 附件名称 |
| `description` | `description` | varchar(255) | 是 |  |  | 说明 | 说明 |
| `sort` | `sort` | int | 否 | 0 |  | 排序 | 排序 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

**表级约束/索引**

- UNIQUE (industry, code)

### `power_model_rules` — 型号组成字段规则，当前配置立即生效

- 模型：`cono.models.PowerModelRule`
- 用途：型号组成字段规则，当前配置立即生效。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `field_key` | `field_key` | varchar(32) | 否 |  | UNIQUE | 字段标识 | 字段标识 |
| `field_name` | `field_name` | varchar(64) | 否 |  |  | 字段名称 | 字段名称 |
| `sequence` | `sequence` | smallint unsigned | 是 |  |  | 拼接顺序 | 拼接顺序 |
| `is_encoded` | `is_encoded` | tinyint(1) | 否 | True |  | 是否进入型号 | 是否进入型号 |
| `data_source` | `data_source` | varchar(32) | 否 |  | 可选值: constant/power_type/multi_rule/rating/topology/control_mode/output_parameter/regulation_mode/industry/industry_attachment/manual | 数据来源 | 数据来源 |
| `is_required` | `is_required` | tinyint(1) | 否 | True |  | 是否必填 | 是否必填 |
| `format_rule` | `format_rule` | json | 否 | 函数/自动生成 |  | 格式规则 | 格式规则 |
| `condition` | `condition` | json | 否 | 函数/自动生成 |  | 适用条件 | 适用条件 |
| `placeholder` | `placeholder` | varchar(128) | 否 | '' |  | 输入提示 | 输入提示 |
| `help_text` | `help_text` | varchar(255) | 否 | '' |  | 帮助说明 | 帮助说明 |
| `is_active` | `is_active` | tinyint(1) | 否 | True |  | 是否启用 | 是否启用 |
| `create_time` | `create_time` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `update_time` | `update_time` | datetime(6) | 否 | 自动 |  | 更新时间 | 更新时间 |

### `power_model_rule_versions` — 型号规则版本快照，每次配置变更生成一条

- 模型：`cono.models.PowerModelRuleVersion`
- 用途：型号规则版本快照，每次配置变更生成一条。
- 模型说明：配置变更后自动生成的规则快照。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `version_no` | `version_no` | varchar(32) | 否 |  | UNIQUE | 版本号 | 版本号 |
| `is_current` | `is_current` | tinyint(1) | 否 | False |  | 是否当前版本 | 是否当前版本 |
| `rule_snapshot` | `rule_snapshot` | json | 否 | 函数/自动生成 |  | 规则快照 | 规则快照 |
| `change_note` | `change_note` | varchar(255) | 否 | '' |  | 变更说明 | 变更说明 |
| `created_by` | `created_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=PROTECT | 创建人 | 创建人 |
| `created_at` | `created_at` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |

### `power_model_records` — 已生成的完整电源型号记录

- 模型：`cono.models.PowerModelRecord`
- 用途：已生成的完整电源型号记录。parameter_snapshot 保存生成时参数。
- 模型说明：生成的电源型号记录；同一型号只允许一条。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `model_code` | `model_code` | varchar(64) | 否 |  | UNIQUE | 完整型号 | 完整型号 |
| `industry_code` | `industry_code` | varchar(16) | 否 | '' | INDEX | 应用行业编码 | 应用行业编码 |
| `parameter_snapshot` | `parameter_snapshot` | json | 否 | 函数/自动生成 |  | 参数快照 | 参数快照 |
| `rule_version` | `rule_version_id` | int（外键） | 否 |  | INDEX；FK→power_model_rule_versions；on_delete=PROTECT | 规则版本 | 规则版本 |
| `created_by` | `created_by_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=PROTECT | 创建人 | 创建人 |
| `created_at` | `created_at` | datetime(6) | 否 | 自动 |  | 创建时间 | 创建时间 |
| `remark` | `remark` | varchar(255) | 否 | '' |  | 备注 | 备注 |
| `source` | `source` | varchar(16) | 否 | wizard |  | 来源 | 来源 |

### `power_model_audit_logs` — 电源型号配置变更审计日志

- 模型：`cono.models.PowerModelAuditLog`
- 用途：电源型号配置变更审计日志。
- 模型说明：电源型号配置变更审计。

| 字段 | 列名 | 类型（MySQL 参考） | 允许空 | 默认 | 约束/索引 | 中文名 | 说明 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `id` | `id` | int AUTO_INCREMENT | 否 |  | PK；UNIQUE | ID | ID |
| `operator` | `operator_id` | int（外键） | 是 |  | INDEX；FK→user；on_delete=PROTECT | 操作人 | 操作人 |
| `operation_type` | `operation_type` | varchar(16) | 否 |  | 可选值: create/update/disable/enable/import | 操作类型 | 操作类型 |
| `target_type` | `target_type` | varchar(32) | 否 |  |  | 对象类型 | 对象类型 |
| `target_id` | `target_id` | varchar(64) | 否 | '' |  | 对象 ID | 对象 ID |
| `before_data` | `before_data` | json | 否 | 函数/自动生成 |  | 修改前 | 修改前 |
| `after_data` | `after_data` | json | 否 | 函数/自动生成 |  | 修改后 | 修改后 |
| `remark` | `remark` | varchar(255) | 否 | '' |  | 说明 | 说明 |
| `ip` | `ip` | varchar(64) | 否 | '' |  | 操作 IP | 操作 IP |
| `created_at` | `created_at` | datetime(6) | 否 | 自动 |  | 操作时间 | 操作时间 |
