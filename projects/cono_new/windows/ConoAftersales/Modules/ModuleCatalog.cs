using ConoAftersales.Models;

namespace ConoAftersales.Modules;

public static class ModuleCatalog
{
    private static FieldDefinition Text(
        string key,
        string label,
        bool required = false,
        string? placeholder = null,
        bool multiline = false,
        bool readOnlyOnEdit = false) => new()
    {
        Key = key,
        Label = label,
        Kind = multiline ? FieldKind.Multiline : FieldKind.Text,
        Required = required,
        Placeholder = placeholder,
        ReadOnlyOnEdit = readOnlyOnEdit
    };

    private static FieldDefinition Password(string key, string label, string? placeholder = null) => new()
    {
        Key = key,
        Label = label,
        Kind = FieldKind.Password,
        Placeholder = placeholder
    };

    private static FieldDefinition DateField(string key, string label, bool required = false) => new()
    {
        Key = key,
        Label = label,
        Kind = FieldKind.Date,
        Required = required
    };

    private static FieldDefinition Toggle(string key, string label) => new()
    {
        Key = key,
        Label = label,
        Kind = FieldKind.Toggle
    };

    private static FieldDefinition Picker(
        string key,
        string label,
        OptionSource source = OptionSource.None,
        bool required = false,
        bool readOnlyOnEdit = false,
        params OptionItem[] options) => new()
    {
        Key = key,
        Label = label,
        Kind = FieldKind.Picker,
        OptionSource = source,
        Required = required,
        ReadOnlyOnEdit = readOnlyOnEdit,
        Options = options.ToList()
    };

    private static OptionItem Opt(string id, string label) => new() { Id = id, Label = label };

    private static ColumnDefinition Col(string key, string title) => new() { Key = key, Title = title };

    public static readonly IReadOnlyList<ModuleDefinition> All = new List<ModuleDefinition>
    {
        // ── 基础资料 ──────────────────────────────────────────────
        new()
        {
            Key = "customer", Title = "客户管理", Category = "basic", Glyph = "\uE716",
            Endpoint = "customer/", SearchKey = "keyword",
            PermissionCodes = new[] { "customer_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new()
            {
                Col("company_name", "客户名称"), Col("contacts", "联系人"), Col("phone", "电话"),
                Col("address", "地址"), Col("saler_name", "业务经理")
            },
            Fields = new()
            {
                Text("company_name", "客户名称", true, "请输入客户名称"),
                Picker("saler", "业务经理", OptionSource.Users),
                Text("address", "地址", false, "选填", true),
                Text("tax_number", "税号", false, "选填"),
                Text("bank_name", "开户行", false, "选填"),
                Text("bank_account", "账号", false, "选填"),
                Text("bank_code", "开户行号", false, "选填")
            }
        },
        new()
        {
            Key = "product", Title = "产品管理", Category = "basic", Glyph = "\uE7B8",
            Endpoint = "product/", SearchKey = "keyword",
            PermissionCodes = new[] { "product_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new()
            {
                Col("category_name", "产品名称"), Col("model", "产品型号"),
                Col("warehouse_name", "仓库"), Col("description", "产品描述")
            },
            Fields = new()
            {
                Picker("productcategory", "产品名称", OptionSource.Categories, true),
                Text("model", "产品型号", true, "如：KLD-500"),
                Picker("warehouse", "仓库", OptionSource.Warehouses, true),
                Text("description", "产品描述", false, "选填", true)
            }
        },
        new()
        {
            Key = "productCategory", Title = "产品分类", Category = "basic", Glyph = "\uE8FD",
            Endpoint = "productcategory/", SearchKey = "keyword",
            PermissionCodes = new[] { "productcategory_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new() { Col("name", "分类名称"), Col("description", "描述") },
            Fields = new()
            {
                Text("name", "分类名称", true, "请输入分类名称"),
                Text("description", "描述", false, "选填")
            }
        },
        new()
        {
            Key = "warehouse", Title = "仓库管理", Category = "basic", Glyph = "\uE80F",
            Endpoint = "warehouse/", SearchKey = "search",
            PermissionCodes = new[] { "warehouse_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new() { Col("name", "仓库名称"), Col("address", "仓库地址") },
            Fields = new()
            {
                Text("name", "仓库名称", true, "请输入仓库名称"),
                Text("address", "仓库地址", false, "请输入仓库地址")
            }
        },
        new()
        {
            Key = "department", Title = "部门管理", Category = "basic", Glyph = "\uE716",
            Endpoint = "department/", SearchKey = "search",
            PermissionCodes = new[] { "department_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new() { Col("title", "部门名称"), Col("description", "部门描述") },
            Fields = new()
            {
                Text("title", "部门名称", true, "请输入部门名称"),
                Text("description", "部门描述", false, "选填", true)
            }
        },
        new()
        {
            Key = "company", Title = "公司信息", Category = "basic", Glyph = "\uE821",
            Endpoint = "company/", SearchKey = "search",
            PermissionCodes = new[] { "company_show" },
            Columns = new()
            {
                Col("company_name", "公司名称"), Col("company_phone", "公司电话"),
                Col("company_email", "公司邮箱")
            }
        },

        // ── 系统设置 ──────────────────────────────────────────────
        new()
        {
            Key = "systemSetting", Title = "基本设置", Category = "system", Glyph = "\uE713",
            PermissionCodes = new[] { "systemsetting_show" },
            Columns = new() { Col("site_title", "网站标题"), Col("page_size", "每页条数") }
        },
        new()
        {
            Key = "user", Title = "用户管理", Category = "system", Glyph = "\uE77B",
            Endpoint = "user/", SearchKey = "search",
            PermissionCodes = new[] { "user_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new()
            {
                Col("username", "姓名"), Col("gender_display", "性别"), Col("id_number", "身份证号"),
                Col("phone", "手机"), Col("department_name", "所属部门"),
                Col("role_display", "角色"), Col("create_date", "入职时间")
            },
            Fields = new()
            {
                Text("username", "姓名", true, "请输入姓名"),
                Picker("gender", "性别", options: new[] { Opt("1", "男"), Opt("2", "女") }),
                Text("id_number", "身份证号", true, "请输入身份证号"),
                Text("phone", "手机", true, "请输入手机号"),
                DateField("create_date", "入职时间", true),
                Picker("department", "所属部门", OptionSource.Departments, true),
                Picker("role", "所属角色", OptionSource.Roles, true),
                Password("password", "密码", "编辑时留空则不修改"),
                Text("address", "地址", false, "选填", true)
            }
        },
        new()
        {
            Key = "role", Title = "权限管理", Category = "system", Glyph = "\uE72E",
            Endpoint = "auth-role/", SearchKey = "search",
            PermissionCodes = new[] { "auth_role_list", "auth_user_permission" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new()
            {
                Col("key", "角色标识"), Col("name", "角色名称"),
                Col("permissions", "权限数"), Col("menus", "菜单数")
            },
            Fields = new()
            {
                Text("key", "角色标识", true, "如：sales2", readOnlyOnEdit: true),
                Text("name", "角色名称", true, "如：销售组长")
            }
        },
        new()
        {
            Key = "announcement", Title = "公告管理", Category = "system", Glyph = "\uE789",
            Endpoint = "announcement/", SearchKey = "search",
            PermissionCodes = Array.Empty<string>(),
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new()
            {
                Col("kind_display", "类型"), Col("title", "标题"),
                Col("publisher_name", "发布人"), Col("publish_time", "发布时间")
            },
            Fields = new()
            {
                Text("title", "标题", true, "请输入公告标题"),
                Picker("kind", "类型", options: new[] { Opt("1", "公告"), Opt("2", "通知") }),
                Toggle("is_top", "置顶"),
                Toggle("is_active", "发布"),
                Text("content", "内容", true, "请输入公告内容", true)
            }
        },
        new()
        {
            Key = "log", Title = "操作日志", Category = "system", Glyph = "\uE81C",
            Endpoint = "log/", SearchKey = "search",
            PermissionCodes = new[] { "get_log" },
            Columns = new()
            {
                Col("timestamp", "日期"), Col("user_name", "用户"),
                Col("action", "操作内容"), Col("ip", "记录IP")
            }
        },
        new()
        {
            Key = "backup", Title = "数据备份", Category = "system", Glyph = "\uE8F4",
            PermissionCodes = new[] { "backup_database", "restore_database" },
            Columns = new()
            {
                Col("name", "备份文件"), Col("size", "大小"), Col("created", "创建时间")
            }
        },
        new()
        {
            Key = "accountVault", Title = "账号密码", Category = "system", Glyph = "\uE8D7",
            Endpoint = "account-vault/", SearchKey = "search",
            PermissionCodes = new[] { "account_vault_list" },
            CanCreate = true, CanEdit = true, CanDelete = true,
            Columns = new()
            {
                Col("category", "分类"), Col("name", "平台名称"),
                Col("url", "网址"), Col("account", "登录账号")
            },
            Fields = new()
            {
                Text("category", "分类", false, "选填，如：银行、邮箱"),
                Text("name", "平台名称", true, "请输入平台名称"),
                Text("url", "网址", false, "选填"),
                Text("account", "登录账号", false, "选填"),
                Password("password", "登录密码", "选填"),
                Text("remark", "备注", false, "选填", true)
            }
        },

        // ── 业务 ──────────────────────────────────────────────────
        new()
        {
            Key = "contract", Title = "合同管理", Category = "business", Glyph = "\uE8A5",
            Endpoint = "contract/", SearchKey = "search",
            PermissionCodes = new[] { "contract_list" },
            Columns = new()
            {
                Col("contract_number", "合同号"), Col("customer_name", "客户名称"),
                Col("total_price", "金额"), Col("date", "日期"),
                Col("saler_name", "业务经理"), Col("payment_ratio", "回款比例"),
                Col("invoice_ratio", "开票比例")
            }
        },
        new()
        {
            Key = "contractProduct", Title = "合同产品", Category = "business", Glyph = "\uE8FD",
            Endpoint = "contract-product/", SearchKey = "keyword",
            PermissionCodes = new[] { "contract_product", "contract_list" },
            Columns = new()
            {
                Col("contract_number", "合同号"), Col("customer_name", "客户名称"),
                Col("category_name", "产品名称"), Col("product_model", "产品型号"),
                Col("quantity", "数量"), Col("price", "单价"), Col("total_price", "金额")
            }
        },
        new()
        {
            Key = "collection", Title = "回款管理", Category = "business", Glyph = "\uE8C7",
            Endpoint = "collection/", SearchKey = "search",
            PermissionCodes = new[] { "collection_list" },
            Columns = new()
            {
                Col("contract_number", "合同号"), Col("customer_name", "客户名称"),
                Col("amount", "金额"), Col("date", "日期"),
                Col("collection_method_display", "方式"), Col("saler_name", "业务经理")
            }
        },
        new()
        {
            Key = "invoice", Title = "发票管理", Category = "business", Glyph = "\uE8A5",
            Endpoint = "invoice/", SearchKey = "search",
            PermissionCodes = new[] { "invoice_list" },
            Columns = new()
            {
                Col("contract_number", "合同号"), Col("customer_name", "客户名称"),
                Col("amount", "金额"), Col("date", "日期"), Col("invoice_man_name", "开票人")
            }
        },

        // ── 生产交付 ──────────────────────────────────────────────
        new()
        {
            Key = "plan", Title = "生产计划", Category = "production", Glyph = "\uE787",
            Endpoint = "plan/", SearchKey = "search",
            PermissionCodes = new[] { "plan_list" },
            Columns = new()
            {
                Col("plan_number", "计划编号"), Col("customer_name", "客户"),
                Col("product_model", "产品型号"), Col("quantity", "数量"),
                Col("production_man_name", "生产负责人"), Col("completed_status_display", "状态")
            }
        },
        new()
        {
            Key = "task", Title = "派任务单", Category = "production", Glyph = "\uE724",
            Endpoint = "task/", SearchKey = "search",
            PermissionCodes = new[] { "task_list" },
            Columns = new()
            {
                Col("plan_number", "计划编号"), Col("customer_name", "客户"),
                Col("production_man_name", "生产负责人"), Col("configuration", "配置")
            }
        },
        new()
        {
            Key = "delivery", Title = "发货管理", Category = "production", Glyph = "\uE7B8",
            Endpoint = "delivery/", SearchKey = "search",
            PermissionCodes = new[] { "delivery_list" },
            Columns = new()
            {
                Col("customer_name", "客户"), Col("contract_number", "合同号"),
                Col("delivery_man_name", "发货人"), Col("plan_quantity", "数量"),
                Col("address", "地址")
            }
        },
        new()
        {
            Key = "contractFile", Title = "资料上传", Category = "production", Glyph = "\uE898",
            Endpoint = "contract-file/", SearchKey = "keyword",
            PermissionCodes = new[] { "contract_file_list", "contract_file" },
            Columns = new()
            {
                Col("plan_number", "项目编号"), Col("productcategory_name", "产品名称"),
                Col("product_model", "型号"), Col("quantity", "数量")
            }
        },
        new()
        {
            Key = "productLabel", Title = "产品铭牌", Category = "production", Glyph = "\uE8EC",
            Endpoint = "product-label/", SearchKey = "q",
            PermissionCodes = new[] { "productlabel_list" },
            Columns = new()
            {
                Col("productcategory_name", "产品名称"), Col("product_model", "产品型号"),
                Col("power", "功率(kW)"), Col("frequency", "频率(kHz)")
            }
        },

        // ── 售后 ──────────────────────────────────────────────────
        new()
        {
            Key = "service", Title = "售后服务", Category = "service", Glyph = "\uE90F",
            Endpoint = "service/", SearchKey = "search",
            PermissionCodes = new[] { "service_list" },
            Columns = new()
            {
                Col("service_number", "服务单号"), Col("customer_name", "客户"),
                Col("product_model", "产品型号"), Col("date", "日期"),
                Col("repairman_name", "维修人"), Col("warranty_display", "保修")
            }
        },
        new()
        {
            Key = "serviceDetail", Title = "维修记录", Category = "service", Glyph = "\uE70F",
            Endpoint = "servicedetail/", SearchKey = "search",
            PermissionCodes = new[] { "servicedetail_list" },
            Columns = new()
            {
                Col("service_number", "服务单号"), Col("customer_name", "客户"),
                Col("product_model", "产品型号"), Col("product_number", "产品编号"),
                Col("service_date", "日期"), Col("repairman_name", "维修人")
            }
        },
        new()
        {
            Key = "returnProduct", Title = "售后返件", Category = "service", Glyph = "\uE7B8",
            Endpoint = "return-product/", SearchKey = "search",
            PermissionCodes = new[] { "return_product_list" },
            Columns = new()
            {
                Col("service_number", "服务单号"), Col("customer_name", "客户"),
                Col("product_model", "产品型号"), Col("user_name", "经办人")
            }
        },
        new()
        {
            Key = "flowArchive", Title = "产品档案", Category = "service", Glyph = "\uE8B7",
            Endpoint = "flow-archive/", SearchKey = "search",
            PermissionCodes = new[] { "flow_archive_list" },
            Columns = new()
            {
                Col("serial_number", "序列号"), Col("product_model", "产品型号"),
                Col("customer_name", "客户"), Col("status_display", "状态"),
                Col("location_type_display", "位置")
            }
        },
        new()
        {
            Key = "flowOut", Title = "寄出登记", Category = "service", Glyph = "\uE724",
            Endpoint = "flow-out/", SearchKey = "search",
            PermissionCodes = new[] { "flow_out_list" },
            Columns = new()
            {
                Col("flow_number", "寄出单号"), Col("customer_name", "客户"),
                Col("product_model", "产品型号"), Col("archive_serial", "序列号"),
                Col("status_display", "状态")
            }
        },
        new()
        {
            Key = "flowReturn", Title = "返回登记", Category = "service", Glyph = "\uE7C1",
            Endpoint = "flow-return/", SearchKey = "search",
            PermissionCodes = new[] { "flow_return_list" },
            Columns = new()
            {
                Col("flow_number", "寄出单号"), Col("customer_name", "客户"),
                Col("archive_serial", "序列号"), Col("result_status_display", "结果"),
                Col("service_number", "服务单号")
            }
        }
    };

    public static ModuleDefinition? ByKey(string key) => All.FirstOrDefault(m => m.Key == key);

    public static IEnumerable<ModuleDefinition> ForCategory(string category) =>
        All.Where(m => m.Category == category);
}
