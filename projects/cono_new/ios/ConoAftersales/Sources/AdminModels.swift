import Foundation

enum AdminCategory: String, CaseIterable, Identifiable {
    case basic = "基础资料"
    case business = "业务单据"
    case production = "生产交付"
    case system = "系统设置"

    var id: String { rawValue }

    var icon: String {
        switch self {
        case .business: return "briefcase"
        case .production: return "hammer"
        case .basic: return "square.grid.2x2"
        case .system: return "gearshape.2"
        }
    }
}

struct AdminColumn {
    let key: String
    let title: String
}

enum AdminModule: String, CaseIterable, Identifiable, Equatable {
    case customer
    case product
    case productCategory
    case warehouse
    case department
    case company
    case contractFile
    case productLabel
    case shippingDocs
    case powerModel
    case contractProduct
    case accounts
    case menuColumns
    case systemSetting
    case user
    case role
    case announcement
    case log
    case backup
    case accountVault

    var id: String { rawValue }

    var title: String {
        switch self {
        case .customer: return "客户管理"
        case .productCategory: return "产品分类"
        case .product: return "产品管理"
        case .warehouse: return "仓库管理"
        case .productLabel: return "产品铭牌"
        case .contractFile: return "项目资料"
        case .shippingDocs: return "发货资料"
        case .powerModel: return "电源型号选型"
        case .contractProduct: return "合同产品展示"
        case .menuColumns: return "栏目管理"
        case .department: return "部门管理"
        case .user: return "用户管理"
        case .role: return "权限管理"
        case .announcement: return "公告管理"
        case .log: return "操作日志"
        case .accountVault: return "账号密码"
        case .accounts: return "应收应付"
        case .company: return "公司信息"
        case .systemSetting: return "基本设置"
        case .backup: return "数据库管理"
        }
    }

    var icon: String {
        switch self {
        case .customer: return "person.2"
        case .productCategory: return "square.grid.2x2"
        case .product: return "shippingbox"
        case .warehouse: return "building.2"
        case .productLabel: return "tag"
        case .contractFile: return "folder"
        case .shippingDocs: return "shippingbox.and.arrow.backward"
        case .powerModel: return "bolt.fill"
        case .contractProduct: return "doc.on.doc"
        case .menuColumns: return "list.bullet.rectangle.portrait"
        case .department: return "building.columns"
        case .user: return "person.crop.rectangle"
        case .role: return "lock.shield"
        case .announcement: return "megaphone"
        case .log: return "list.bullet.rectangle"
        case .accountVault: return "key"
        case .accounts: return "yensign.circle"
        case .company: return "building"
        case .systemSetting: return "gearshape"
        case .backup: return "externaldrive"
        }
    }

    var category: AdminCategory {
        switch self {
        case .customer, .product, .productCategory, .warehouse, .department, .company,
             .productLabel, .powerModel:
            return .basic
        case .contractFile, .shippingDocs:
            return .production
        case .contractProduct, .accounts:
            return .business
        case .systemSetting, .menuColumns, .user, .role, .announcement, .log, .backup,
             .accountVault:
            return .system
        }
    }

    var permissionCodes: [String] {
        switch self {
        case .customer: return ["customer_list"]
        case .productCategory: return ["productcategory_list"]
        case .product: return ["product_list"]
        case .warehouse: return ["warehouse_list"]
        case .productLabel: return ["productlabel_list"]
        case .shippingDocs: return ["projectnameplate_list"]
        case .powerModel: return ["power_model_list", "power_model_generate", "power_config_view"]
        case .contractFile: return ["contract_file_list", "contract_file"]
        case .contractProduct: return ["contract_product", "contract_list"]
        case .department: return ["department_list"]
        case .user: return ["user_list"]
        case .role: return ["auth_role_list", "auth_user_permission"]
        case .announcement: return []
        case .log: return ["get_log"]
        case .accountVault: return ["account_vault_list"]
        case .accounts: return ["chart_list", "chart_bar", "chart_bar2", "chart_pie", "chart_line", "highcharts"]
        case .company: return ["company_show"]
        case .systemSetting: return ["systemsetting_show"]
        case .menuColumns: return ["systemsetting_edit"]
        case .backup: return ["backup_database", "restore_database"]
        }
    }

    @MainActor
    func isVisible(_ auth: AuthStore) -> Bool {
        permissionCodes.isEmpty || permissionCodes.contains { auth.can($0) }
    }

    var endpoint: String? {
        switch self {
        case .customer: return "customer/"
        case .productCategory: return "productcategory/"
        case .product: return "product/"
        case .warehouse: return "warehouse/"
        case .productLabel: return "product-label/"
        case .contractFile: return "contract-file/"
        case .shippingDocs: return "project-nameplate/"
        case .powerModel: return nil
        case .contractProduct: return "contract-product/"
        case .menuColumns: return "menu-columns/"
        case .department: return "department/"
        case .user: return "user/"
        case .role: return "auth-role/"
        case .announcement: return "announcement/"
        case .log: return "log/"
        case .accountVault: return "account-vault/"
        case .company: return "company/"
        case .accounts, .systemSetting, .backup: return nil
        }
    }

    var searchKey: String? {
        switch self {
        case .customer, .productCategory, .product, .contractFile, .contractProduct:
            return "keyword"
        case .warehouse, .department, .user, .role, .announcement, .log, .accountVault:
            return "search"
        case .productLabel:
            return "q"
        case .shippingDocs:
            return "search"
        case .accounts, .company, .systemSetting, .backup, .powerModel, .menuColumns:
            return nil
        }
    }

    var searchPrompt: String {
        switch self {
        case .customer: return "搜索客户名称或联系人"
        case .productCategory: return "搜索分类名称"
        case .product: return "搜索产品型号或描述"
        case .warehouse: return "搜索仓库名称"
        case .productLabel: return "搜索产品型号"
        case .shippingDocs: return "搜索项目号、型号或顺序号"
        case .contractFile: return "搜索项目编号或产品型号"
        case .contractProduct: return "搜索客户、合同号、产品或型号"
        case .department: return "搜索部门名称"
        case .user: return "搜索姓名或手机"
        case .role: return "搜索角色"
        case .announcement: return "搜索公告标题"
        case .log: return "搜索用户或操作内容"
        case .accountVault: return "搜索平台名称或账号"
        default: return "搜索"
        }
    }

    var columns: [AdminColumn] {
        switch self {
        case .customer:
            return [.init(key: "company_name", title: "客户名称"),
                    .init(key: "contacts", title: "联系人"),
                    .init(key: "phone", title: "电话"),
                    .init(key: "address", title: "地址"),
                    .init(key: "saler_name", title: "业务经理")]
        case .productCategory:
            return [.init(key: "name", title: "分类名称"),
                    .init(key: "description", title: "描述")]
        case .product:
            return [.init(key: "category_name", title: "产品名称"),
                    .init(key: "model", title: "产品型号"),
                    .init(key: "warehouse_name", title: "仓库"),
                    .init(key: "description", title: "产品描述")]
        case .warehouse:
            return [.init(key: "name", title: "仓库名称"),
                    .init(key: "address", title: "仓库地址")]
        case .productLabel:
            return [.init(key: "productcategory_name", title: "产品名称"),
                    .init(key: "product_model", title: "产品型号"),
                    .init(key: "power", title: "功率(kW)"),
                    .init(key: "frequency", title: "频率(kHz)")]
        case .contractFile:
            return [.init(key: "plan_number", title: "项目编号"),
                    .init(key: "productcategory_name", title: "产品名称"),
                    .init(key: "product_model", title: "型号"),
                    .init(key: "quantity", title: "数量")]
        case .shippingDocs:
            return [.init(key: "project_number", title: "项目编号"),
                    .init(key: "product_name", title: "产品名称"),
                    .init(key: "product_model", title: "产品型号"),
                    .init(key: "order_number", title: "顺序号"),
                    .init(key: "factory_date", title: "出厂日期")]
        case .powerModel:
            return []
        case .menuColumns:
            return [.init(key: "title", title: "栏目名称"),
                    .init(key: "path", title: "路径"),
                    .init(key: "is_visible", title: "显示")]
        case .contractProduct:
            return [.init(key: "contract_number", title: "合同号"),
                    .init(key: "customer_name", title: "客户名称"),
                    .init(key: "category_name", title: "产品名称"),
                    .init(key: "product_model", title: "产品型号"),
                    .init(key: "quantity", title: "数量"),
                    .init(key: "price", title: "单价"),
                    .init(key: "total_price", title: "金额")]
        case .department:
            return [.init(key: "title", title: "部门名称"),
                    .init(key: "description", title: "部门描述")]
        case .user:
            return [.init(key: "username", title: "姓名"),
                    .init(key: "gender_display", title: "性别"),
                    .init(key: "id_number", title: "身份证号"),
                    .init(key: "phone", title: "手机"),
                    .init(key: "department_name", title: "所属部门"),
                    .init(key: "role_display", title: "角色"),
                    .init(key: "create_date", title: "入职时间")]
        case .role:
            return [.init(key: "key", title: "角色标识"),
                    .init(key: "name", title: "角色名称"),
                    .init(key: "permissions", title: "权限数"),
                    .init(key: "menus", title: "菜单数")]
        case .announcement:
            return [.init(key: "kind_display", title: "类型"),
                    .init(key: "title", title: "标题"),
                    .init(key: "publisher_name", title: "发布人"),
                    .init(key: "publish_time", title: "发布时间")]
        case .log:
            return [.init(key: "timestamp", title: "日期"),
                    .init(key: "user_name", title: "用户"),
                    .init(key: "action", title: "操作内容"),
                    .init(key: "ip", title: "记录IP")]
        case .accountVault:
            return [.init(key: "category", title: "分类"),
                    .init(key: "name", title: "平台名称"),
                    .init(key: "url", title: "网址"),
                    .init(key: "account", title: "登录账号")]
        case .accounts:
            return []
        case .company:
            return [.init(key: "company_name", title: "公司名称"),
                    .init(key: "company_phone", title: "公司电话"),
                    .init(key: "company_email", title: "公司邮箱")]
        case .systemSetting:
            return [.init(key: "site_title", title: "网站标题"),
                    .init(key: "page_size", title: "每页条数")]
        case .backup:
            return [.init(key: "name", title: "备份文件"),
                    .init(key: "size", title: "大小"),
                    .init(key: "created", title: "创建时间")]
        }
    }

    var detailKeys: [String]? {
        switch self {
        case .customer:
            return ["company_name", "phone", "address", "saler_name", "region", "remark",
                    "tax_number", "bank_name", "bank_account", "bank_code", "contacts"]
        case .productCategory:
            return ["name", "description"]
        case .product:
            return ["category_name", "model", "warehouse_name", "description"]
        case .warehouse:
            return ["name", "address"]
        case .shippingDocs:
            return ["project_number", "product_name", "product_model", "content",
                    "order_number", "power", "frequency", "factory_date"]
        case .menuColumns:
            return ["title", "path", "parent_path", "sort", "is_visible"]
        case .contractProduct:
            return ["contract_number", "customer_name", "category_name", "product_model",
                    "quantity", "price", "total_price"]
        case .role:
            return ["key", "name", "builtin", "permissions", "menus"]
        case .announcement:
            return ["kind_display", "title", "content", "publisher_name", "publish_time", "is_active", "attachments"]
        case .accountVault:
            return ["category", "name", "url", "account", "password", "remark"]
        case .company:
            return ["company_name", "company_tax_number", "company_bank_account", "company_bank",
                    "company_bank_code", "company_phone", "company_address", "company_fax",
                    "company_email", "company_website"]
        case .systemSetting:
            return ["site_title", "page_size"]
        case .backup:
            return ["name", "size", "created"]
        case .powerModel:
            return []
        default:
            return nil
        }
    }

    func detailKeys(for record: AdminRecord) -> [String] {
        if let keys = detailKeys { return keys }
        var keys = columns.map(\.key)
        for key in record.values.keys.sorted() where !keys.contains(key) {
            if key == "id" || key.hasPrefix("is_delete") { continue }
            keys.append(key)
        }
        return keys
    }
}

struct AdminRecord: Identifiable {
    let id: String
    let values: [String: Any]

    init(values: [String: Any], fallback: Int) {
        self.values = values
        let rawID: Any
        if let id = values["id"] {
            rawID = id
        } else if let key = values["key"] {
            rawID = key
        } else if let name = values["name"] {
            rawID = name
        } else {
            rawID = fallback
        }
        self.id = String(describing: rawID) + "-" + String(fallback)
    }

    func string(_ key: String) -> String {
        AdminValueFormatter.string(values[key])
    }

    var apiID: String? {
        if let id = values["id"] { return String(describing: id) }
        if let key = values["key"] as? String { return key }
        return nil
    }
}

struct ProductImageItem: Identifiable {
    let id: Int
    let url: String
    let sort: Int

    init?(dict: [String: Any]) {
        guard let id = dict["id"] as? Int,
              let url = dict["url"] as? String else { return nil }
        self.id = id
        self.url = url
        self.sort = dict["sort"] as? Int ?? 0
    }
}

enum AdminValueFormatter {
    static func string(_ value: Any?) -> String {
        guard let value, !(value is NSNull) else { return "-" }
        if let text = value as? String {
            return text.isEmpty ? "-" : text
        }
        if let flag = value as? Bool {
            return flag ? "是" : "否"
        }
        if let number = value as? NSNumber {
            let formatter = NumberFormatter()
            formatter.numberStyle = .decimal
            formatter.maximumFractionDigits = 2
            return formatter.string(from: number) ?? "\(number)"
        }
        if let list = value as? [[String: Any]] {
            return list.map { item in
                let parts = ["name", "phone", "title"].compactMap { item[$0] as? String }.filter { !$0.isEmpty }
                return parts.isEmpty ? "记录" : parts.joined(separator: " ")
            }.joined(separator: "；")
        }
        if let list = value as? [Any] {
            return list.map { string($0) }.joined(separator: "、")
        }
        if let dict = value as? [String: Any] {
            return dict.keys.sorted().map { "\(AdminFieldLabels.label($0))：\(string(dict[$0]))" }.joined(separator: "；")
        }
        return String(describing: value)
    }
}

enum AdminFieldLabels {
    private static let map: [String: String] = [
        "id": "ID",
        "order_number": "序号",
        "company_name": "客户名称",
        "company_tax_number": "公司税号",
        "company_bank_account": "银行账号",
        "company_bank": "开户行",
        "company_bank_code": "银行行号",
        "company_phone": "公司电话",
        "company_address": "公司地址",
        "company_fax": "公司传真",
        "company_email": "公司邮箱",
        "company_website": "公司网址",
        "phone": "电话",
        "address": "地址",
        "region": "区域",
        "remark": "备注",
        "tax_number": "税号",
        "bank_name": "开户行",
        "bank_account": "账号",
        "bank_code": "开户行号",
        "saler_name": "业务经理",
        "saler": "业务员",
        "contacts": "联系人",
        "name": "名称",
        "description": "描述",
        "category_name": "产品名称",
        "productcategory_name": "产品名称",
        "model": "产品型号",
        "product_model": "产品型号",
        "warehouse_name": "仓库",
        "title": "名称",
        "plan_number": "项目编号",
        "quantity": "数量",
        "contract_order_number": "合同",
        "contract_number": "合同号",
        "customer_name": "客户",
        "contract_type_display": "服务类型",
        "price": "单价",
        "total_price": "金额",
        "username": "姓名",
        "gender": "性别",
        "gender_display": "性别",
        "id_number": "身份证号",
        "department": "部门",
        "department_name": "所属部门",
        "role": "角色",
        "role_display": "角色",
        "create_date": "入职时间",
        "key": "角色标识",
        "builtin": "内置",
        "permissions": "权限",
        "menus": "菜单",
        "kind": "类型",
        "kind_display": "类型",
        "content": "内容",
        "publisher_name": "发布人",
        "publish_time": "发布时间",
        "is_active": "状态",
        "attachments": "附件",
        "timestamp": "日期",
        "user_name": "用户",
        "action": "操作内容",
        "ip": "记录IP",
        "category": "分类",
        "url": "网址",
        "account": "登录账号",
        "password": "密码",
        "site_title": "网站标题",
        "page_size": "每页条数",
        "size": "大小",
        "created": "创建时间",
        "power": "电源功率(kW)",
        "frequency": "电源频率(kHz)",
        "sup_capacity": "供电容量(kVA)",
        "sup_voltage": "供电电压(V)",
        "sup_frequency": "供电频率(Hz)",
        "sup_current": "供电电流(A)",
        "max_in_temp": "最高进水温度(°C)",
        "max_pressure": "最大压力(MPa)",
        "min_flow": "最小流量(L/min)",
        "min_pressure": "最小压力(MPa)",
        "electrical_drawings": "电气图",
        "instruction": "说明书",
        "other_file": "其他文件",
        "mechanical_drawings": "机械图纸",
        "packing_list": "装箱清单"
    ]

    static func label(_ key: String) -> String {
        map[key] ?? key.replacingOccurrences(of: "_", with: " ")
    }
}
