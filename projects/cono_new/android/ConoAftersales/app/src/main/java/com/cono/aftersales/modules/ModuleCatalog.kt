package com.cono.aftersales.modules

import com.cono.aftersales.data.ColumnDefinition
import com.cono.aftersales.data.FieldDefinition
import com.cono.aftersales.data.FieldKind
import com.cono.aftersales.data.ModuleCategory
import com.cono.aftersales.data.ModuleDefinition
import com.cono.aftersales.data.OptionItem
import com.cono.aftersales.data.OptionSource
import com.cono.aftersales.data.UserInfo

object ModuleCatalog {
    private fun col(key: String, title: String) = ColumnDefinition(key, title)

    private fun text(
        key: String,
        label: String,
        required: Boolean = false,
        placeholder: String? = null,
        readOnlyOnEdit: Boolean = false,
    ) = FieldDefinition(
        key = key,
        label = label,
        kind = FieldKind.Text,
        required = required,
        placeholder = placeholder,
        readOnlyOnEdit = readOnlyOnEdit,
    )

    private fun password(key: String, label: String, placeholder: String? = null) =
        FieldDefinition(key, label, FieldKind.Password, placeholder = placeholder)

    private fun multiline(key: String, label: String, placeholder: String? = null) =
        FieldDefinition(key, label, FieldKind.Multiline, placeholder = placeholder)

    private fun number(key: String, label: String, required: Boolean = false, placeholder: String? = null) =
        FieldDefinition(key, label, FieldKind.Number, required, placeholder)

    private fun date(key: String, label: String, required: Boolean = false) =
        FieldDefinition(key, label, FieldKind.Date, required)

    private fun toggle(key: String, label: String) =
        FieldDefinition(key, label, FieldKind.Toggle)

    private fun picker(
        key: String,
        label: String,
        source: OptionSource,
        required: Boolean = false,
        options: List<OptionItem> = emptyList(),
    ) = FieldDefinition(
        key = key,
        label = label,
        kind = FieldKind.Picker,
        required = required,
        optionSource = source,
        options = options,
    )

    private val statusOptions = listOf(
        OptionItem("1", "待处理"),
        OptionItem("2", "进行中"),
        OptionItem("3", "已完成"),
    )
    private val genderOptions = listOf(OptionItem("1", "男"), OptionItem("2", "女"))
    private val kindOptions = listOf(OptionItem("1", "通知"), OptionItem("2", "公告"))

    val all: List<ModuleDefinition> = listOf(
        ModuleDefinition(
            key = "contract",
            title = "合同管理",
            subtitle = "合同台账与金额",
            category = ModuleCategory.Business,
            endpoint = "contract/",
            permissionCodes = listOf("contract_list"),
            columns = listOf(col("contract_number", "合同编号"), col("customer_name", "客户"), col("amount", "金额"), col("sign_date", "签订日期")),
            fields = listOf(
                text("contract_number", "合同编号", required = true),
                picker("customer", "客户", OptionSource.Customers, required = true),
                number("amount", "合同金额", required = true),
                date("sign_date", "签订日期", required = true),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "contractProduct",
            title = "合同产品",
            subtitle = "合同产品明细",
            category = ModuleCategory.Business,
            endpoint = "contract-product/",
            permissionCodes = listOf("contract_product", "contract_list"),
            columns = listOf(col("contract", "合同"), col("product", "产品"), col("quantity", "数量"), col("price", "单价")),
            fields = listOf(
                picker("contract", "合同", OptionSource.Contracts, required = true),
                picker("product", "产品", OptionSource.Products, required = true),
                number("quantity", "数量", required = true),
                number("price", "单价"),
            ),
        ),
        ModuleDefinition(
            key = "collection",
            title = "回款管理",
            subtitle = "回款登记",
            category = ModuleCategory.Business,
            endpoint = "collection/",
            permissionCodes = listOf("collection_list"),
            columns = listOf(col("customer_name", "客户"), col("amount", "金额"), col("date", "回款日期")),
            fields = listOf(
                picker("customer", "客户", OptionSource.Customers, required = true),
                number("amount", "回款金额", required = true),
                date("date", "回款日期", required = true),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "invoice",
            title = "发票管理",
            subtitle = "开票记录",
            category = ModuleCategory.Business,
            endpoint = "invoice/",
            permissionCodes = listOf("invoice_list"),
            columns = listOf(col("customer_name", "客户"), col("amount", "金额"), col("contract_uninvoiced_amount", "剩余未开"), col("invoice_number", "发票号"), col("date", "开票日期")),
            fields = listOf(
                picker("customer", "客户", OptionSource.Customers, required = true),
                number("amount", "开票金额", required = true),
                text("invoice_number", "发票号", required = true),
                date("date", "开票日期", required = true),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "accounts",
            title = "应收应付",
            subtitle = "开票/未开票应收",
            category = ModuleCategory.Business,
            endpoint = "contract/ar/",
            permissionCodes = listOf("chart_list", "chart_bar", "chart_bar2", "chart_pie", "chart_line", "highcharts"),
            customScreen = "accounts",
        ),
        ModuleDefinition(
            key = "plan",
            title = "生产计划",
            subtitle = "生产排程",
            category = ModuleCategory.Production,
            endpoint = "plan/",
            permissionCodes = listOf("plan_list"),
            columns = listOf(col("plan_number", "计划编号"), col("product_name", "产品"), col("quantity", "数量"), col("status", "状态")),
            fields = listOf(
                text("plan_number", "计划编号", required = true),
                picker("contract", "合同", OptionSource.Contracts),
                picker("product", "产品", OptionSource.Products, required = true),
                number("quantity", "数量", required = true),
                date("start_date", "开始日期"),
                date("end_date", "结束日期"),
                picker("status", "状态", OptionSource.Static, options = statusOptions),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "projectProgress",
            title = "项目进度",
            subtitle = "生产交付进度",
            category = ModuleCategory.Production,
            endpoint = "project-progress/",
            permissionCodes = listOf("plan_list"),
            columns = listOf(
                col("project_number", "项目"),
                col("customer_name", "客户"),
                col("progress_status_display", "状态"),
                col("progress_percent", "进度"),
                col("delivery_date", "交期"),
            ),
            searchKey = null,
            canCreate = false,
            canEdit = false,
            canDelete = false,
            customScreen = "projectProgress",
        ),
        ModuleDefinition(
            key = "task",
            title = "派任务单",
            subtitle = "生产任务",
            category = ModuleCategory.Production,
            endpoint = "task/",
            permissionCodes = listOf("task_list"),
            columns = listOf(col("task_number", "任务编号"), col("title", "任务"), col("assignee", "负责人"), col("status", "状态")),
            fields = listOf(
                text("task_number", "任务编号", required = true),
                text("title", "任务名称", required = true),
                picker("assignee", "负责人", OptionSource.Users),
                picker("plan", "生产计划", OptionSource.Plans),
                date("deadline", "截止日期"),
                picker("status", "状态", OptionSource.Static, options = statusOptions),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "delivery",
            title = "发货管理",
            subtitle = "发货记录",
            category = ModuleCategory.Production,
            endpoint = "delivery/",
            permissionCodes = listOf("delivery_list"),
            columns = listOf(col("delivery_number", "发货单号"), col("customer_name", "客户"), col("quantity", "数量"), col("date", "发货日期")),
            fields = listOf(
                text("delivery_number", "发货单号", required = true),
                picker("contract", "合同", OptionSource.Contracts),
                picker("customer", "客户", OptionSource.Customers, required = true),
                number("quantity", "数量", required = true),
                date("date", "发货日期", required = true),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "contractFile",
            title = "资料上传",
            subtitle = "合同附件",
            category = ModuleCategory.Production,
            endpoint = "contract-file/",
            permissionCodes = listOf("contract_file_list", "contract_file"),
            columns = listOf(col("contract", "合同"), col("name", "资料名称"), col("file", "文件")),
            fields = listOf(
                picker("contract", "合同", OptionSource.Contracts, required = true),
                text("name", "资料名称", required = true),
                text("file", "文件地址"),
            ),
        ),
        ModuleDefinition(
            key = "productLabel",
            title = "产品铭牌",
            subtitle = "铭牌参数",
            category = ModuleCategory.Production,
            endpoint = "product-label/",
            permissionCodes = listOf("productlabel_list"),
            columns = listOf(col("product", "产品"), col("label", "参数"), col("value", "值")),
            fields = listOf(
                picker("product", "产品", OptionSource.Products, required = true),
                text("label", "参数名称", required = true),
                text("value", "参数值"),
            ),
        ),
        ModuleDefinition(
            key = "service",
            title = "售后服务",
            subtitle = "服务工单",
            category = ModuleCategory.Service,
            endpoint = "service/",
            permissionCodes = listOf("service_list"),
            columns = listOf(col("service_number", "服务单号"), col("customer_name", "客户"), col("product_name", "产品"), col("status", "状态")),
            fields = listOf(
                text("service_number", "服务单号", required = true),
                picker("customer", "客户", OptionSource.Customers, required = true),
                picker("product", "产品", OptionSource.Products),
                multiline("fault", "故障描述"),
                picker("status", "状态", OptionSource.Static, options = statusOptions),
                date("date", "服务日期"),
            ),
        ),
        ModuleDefinition(
            key = "servicedetail",
            title = "维修记录",
            subtitle = "维修过程与结果",
            category = ModuleCategory.Service,
            endpoint = "servicedetail/",
            permissionCodes = listOf("servicedetail_list"),
            columns = listOf(col("service", "服务单"), col("detail", "维修内容"), col("result", "结果")),
            fields = listOf(
                picker("service", "服务单", OptionSource.Services, required = true),
                multiline("detail", "维修内容"),
                multiline("result", "维修结果"),
                date("date", "维修日期"),
            ),
        ),
        ModuleDefinition(
            key = "returnProduct",
            title = "售后返件",
            subtitle = "返件登记",
            category = ModuleCategory.Service,
            endpoint = "return-product/",
            permissionCodes = listOf("return_product_list"),
            columns = listOf(col("return_number", "返件单号"), col("customer_name", "客户"), col("product_name", "产品"), col("quantity", "数量")),
            fields = listOf(
                text("return_number", "返件单号", required = true),
                picker("customer", "客户", OptionSource.Customers, required = true),
                picker("product", "产品", OptionSource.Products, required = true),
                number("quantity", "数量", required = true),
                multiline("reason", "返件原因"),
                date("date", "返件日期"),
            ),
        ),
        ModuleDefinition(
            key = "flowArchive",
            title = "产品档案",
            subtitle = "产品流转档案",
            category = ModuleCategory.Service,
            endpoint = "flow-archive/",
            permissionCodes = listOf("flow_archive_list"),
            columns = listOf(col("product_name", "产品"), col("serial_number", "序列号"), col("customer_name", "客户"), col("status", "状态")),
            fields = listOf(
                picker("product", "产品", OptionSource.Products, required = true),
                text("serial_number", "序列号"),
                picker("customer", "客户", OptionSource.Customers),
                picker("status", "状态", OptionSource.Static, options = statusOptions),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "flowOut",
            title = "寄出登记",
            subtitle = "产品寄出",
            category = ModuleCategory.Service,
            endpoint = "flow-out/",
            permissionCodes = listOf("flow_out_list"),
            columns = listOf(col("out_number", "寄出单号"), col("customer_name", "客户"), col("product_name", "产品"), col("date", "日期")),
            fields = listOf(
                text("out_number", "寄出单号", required = true),
                picker("customer", "客户", OptionSource.Customers, required = true),
                picker("product", "产品", OptionSource.Products, required = true),
                number("quantity", "数量"),
                date("date", "寄出日期"),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "flowReturn",
            title = "返回登记",
            subtitle = "产品返回",
            category = ModuleCategory.Service,
            endpoint = "flow-return/",
            permissionCodes = listOf("flow_return_list"),
            columns = listOf(col("return_number", "返回单号"), col("customer_name", "客户"), col("product_name", "产品"), col("date", "日期")),
            fields = listOf(
                text("return_number", "返回单号", required = true),
                picker("customer", "客户", OptionSource.Customers, required = true),
                picker("product", "产品", OptionSource.Products, required = true),
                number("quantity", "数量"),
                date("date", "返回日期"),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "customer",
            title = "客户管理",
            subtitle = "客户档案与开票资料",
            category = ModuleCategory.Basic,
            endpoint = "customer/",
            permissionCodes = listOf("customer_list"),
            columns = listOf(col("company_name", "客户名称"), col("saler", "业务经理"), col("phone", "电话"), col("address", "地址")),
            fields = listOf(
                text("company_name", "客户名称", required = true),
                picker("saler", "业务经理", OptionSource.Users),
                multiline("address", "地址"),
                text("tax_number", "税号"),
                text("bank_name", "开户行"),
                text("bank_account", "账号"),
                text("bank_code", "开户行号"),
            ),
        ),
        ModuleDefinition(
            key = "product",
            title = "产品管理",
            subtitle = "产品型号与仓库",
            category = ModuleCategory.Basic,
            endpoint = "product/",
            permissionCodes = listOf("product_list"),
            columns = listOf(col("productcategory", "产品分类"), col("model", "产品型号"), col("warehouse", "仓库"), col("description", "描述")),
            fields = listOf(
                picker("productcategory", "产品分类", OptionSource.Categories, required = true),
                text("model", "产品型号", required = true),
                picker("warehouse", "仓库", OptionSource.Warehouses, required = true),
                multiline("description", "产品描述"),
            ),
        ),
        ModuleDefinition(
            key = "productCategory",
            title = "产品分类",
            subtitle = "产品分类",
            category = ModuleCategory.Basic,
            endpoint = "productcategory/",
            permissionCodes = listOf("productcategory_list"),
            columns = listOf(col("name", "分类名称"), col("description", "描述")),
            fields = listOf(
                text("name", "分类名称", required = true),
                text("description", "描述"),
            ),
        ),
        ModuleDefinition(
            key = "warehouse",
            title = "仓库管理",
            subtitle = "仓库档案",
            category = ModuleCategory.Basic,
            endpoint = "warehouse/",
            permissionCodes = listOf("warehouse_list"),
            columns = listOf(col("name", "仓库名称"), col("address", "地址")),
            fields = listOf(
                text("name", "仓库名称", required = true),
                text("address", "仓库地址"),
            ),
        ),
        ModuleDefinition(
            key = "department",
            title = "部门管理",
            subtitle = "组织部门",
            category = ModuleCategory.Basic,
            endpoint = "department/",
            permissionCodes = listOf("department_list"),
            columns = listOf(col("title", "部门名称"), col("description", "描述")),
            fields = listOf(
                text("title", "部门名称", required = true),
                multiline("description", "部门描述"),
            ),
        ),
        ModuleDefinition(
            key = "company",
            title = "公司信息",
            subtitle = "公司抬头与银行信息",
            category = ModuleCategory.Basic,
            endpoint = "company/",
            permissionCodes = listOf("company_show"),
            customScreen = "company",
        ),
        ModuleDefinition(
            key = "user",
            title = "用户管理",
            subtitle = "账号与角色",
            category = ModuleCategory.System,
            endpoint = "user/",
            permissionCodes = listOf("user_list"),
            columns = listOf(col("username", "姓名"), col("role", "角色"), col("phone", "手机"), col("department", "部门")),
            fields = listOf(
                text("username", "姓名", required = true),
                picker("gender", "性别", OptionSource.Static, options = genderOptions),
                text("id_number", "身份证号", required = true),
                text("phone", "手机", required = true),
                date("create_date", "入职时间", required = true),
                picker("department", "所属部门", OptionSource.Departments, required = true),
                picker("role", "所属角色", OptionSource.Roles, required = true),
                password("password", "密码", placeholder = "编辑时留空则不修改"),
                multiline("address", "地址"),
            ),
        ),
        ModuleDefinition(
            key = "role",
            title = "权限管理",
            subtitle = "角色权限配置",
            category = ModuleCategory.System,
            endpoint = "auth-role/",
            permissionCodes = listOf("auth_role_list", "auth_user_permission"),
            columns = listOf(col("key", "角色标识"), col("name", "角色名称")),
            fields = listOf(
                text("key", "角色标识", required = true, placeholder = "如：sales2", readOnlyOnEdit = true),
                text("name", "角色名称", required = true),
            ),
        ),
        ModuleDefinition(
            key = "announcement",
            title = "公告管理",
            subtitle = "公告与通知",
            category = ModuleCategory.System,
            endpoint = "announcement/",
            permissionCodes = emptyList(),
            columns = listOf(col("title", "标题"), col("kind", "类型"), col("is_active", "状态")),
            fields = listOf(
                text("title", "标题", required = true),
                multiline("content", "内容"),
                picker("kind", "类型", OptionSource.Static, options = kindOptions),
                toggle("is_active", "发布"),
            ),
        ),
        ModuleDefinition(
            key = "log",
            title = "操作日志",
            subtitle = "操作记录",
            category = ModuleCategory.System,
            endpoint = "log/",
            permissionCodes = listOf("get_log"),
            columns = listOf(col("user", "用户"), col("action", "操作"), col("created_at", "时间")),
            canCreate = false,
            canEdit = false,
            canDelete = false,
        ),
        ModuleDefinition(
            key = "backup",
            title = "数据备份",
            subtitle = "数据库备份恢复",
            category = ModuleCategory.System,
            endpoint = "backup/",
            permissionCodes = listOf("backup_database", "restore_database"),
            customScreen = "backup",
        ),
        ModuleDefinition(
            key = "accountVault",
            title = "账号密码",
            subtitle = "账号密码保管",
            category = ModuleCategory.System,
            endpoint = "account-vault/",
            permissionCodes = listOf("account_vault_list"),
            columns = listOf(col("name", "名称"), col("username", "账号"), col("url", "地址")),
            fields = listOf(
                text("name", "名称", required = true),
                text("username", "账号"),
                password("password", "密码"),
                text("url", "地址"),
                multiline("remark", "备注"),
            ),
        ),
        ModuleDefinition(
            key = "systemSetting",
            title = "基本设置",
            subtitle = "网站标题与分页",
            category = ModuleCategory.System,
            endpoint = "system-setting/",
            permissionCodes = listOf("systemsetting_show"),
            customScreen = "systemSetting",
        ),
    )

    val byKey: Map<String, ModuleDefinition> = all.associateBy { it.key }

    fun find(key: String): ModuleDefinition = byKey[key] ?: error("未知模块：$key")

    fun forCategory(category: ModuleCategory, user: UserInfo?): List<ModuleDefinition> =
        all.filter { it.category == category && it.visible(user) }
}
