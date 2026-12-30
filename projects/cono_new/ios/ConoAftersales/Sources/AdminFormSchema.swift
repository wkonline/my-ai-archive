import SwiftUI

enum AdminFieldKind {
    case text
    case secure
    case multiline
    case number
    case date
    case toggle
    case picker
}

enum AdminOptionSource: Hashable {
    case users
    case departments
    case roles
    case categories
    case warehouses
    case plans
}

struct AdminOption: Identifiable {
    let id: String
    let label: String
    var intValue: Int? = nil
}

struct AdminField: Identifiable {
    let key: String
    let label: String
    var kind: AdminFieldKind = .text
    var required: Bool = false
    var placeholder: String?
    var optionSource: AdminOptionSource?
    var options: [AdminOption] = []
    var readOnlyOnEdit: Bool = false

    var id: String { key }
}

extension AdminModule {
    var tint: Color {
        switch self {
        case .customer: return Color(red: 0.12, green: 0.48, blue: 0.96)
        case .product: return Color(red: 0.35, green: 0.34, blue: 0.84)
        case .productCategory: return Color(red: 0.20, green: 0.60, blue: 0.86)
        case .warehouse: return Color(red: 0.20, green: 0.65, blue: 0.55)
        case .department: return Color(red: 0.42, green: 0.36, blue: 0.78)
        case .company: return Color(red: 0.10, green: 0.55, blue: 0.75)
        case .contractFile: return Color(red: 0.25, green: 0.55, blue: 0.90)
        case .productLabel: return Color(red: 0.85, green: 0.45, blue: 0.20)
        case .shippingDocs: return Color(red: 0.20, green: 0.62, blue: 0.55)
        case .powerModel: return Color(red: 0.95, green: 0.60, blue: 0.10)
        case .contractProduct: return Color(red: 0.20, green: 0.55, blue: 0.45)
        case .menuColumns: return Color(red: 0.40, green: 0.45, blue: 0.60)
        case .accounts: return Color(red: 0.90, green: 0.55, blue: 0.10)
        case .systemSetting: return Color(red: 0.35, green: 0.42, blue: 0.50)
        case .user: return Color(red: 0.15, green: 0.50, blue: 0.85)
        case .role: return Color(red: 0.55, green: 0.35, blue: 0.80)
        case .announcement: return Color(red: 0.90, green: 0.42, blue: 0.35)
        case .log: return Color(red: 0.45, green: 0.50, blue: 0.58)
        case .backup: return Color(red: 0.30, green: 0.55, blue: 0.60)
        case .accountVault: return Color(red: 0.80, green: 0.50, blue: 0.15)
        }
    }

    var subtitle: String {
        switch self {
        case .customer: return "客户档案与开票资料"
        case .product: return "产品型号与仓库"
        case .productCategory: return "产品分类"
        case .warehouse: return "仓库档案"
        case .department: return "组织部门"
        case .company: return "公司抬头与银行信息"
        case .contractFile: return "生产交付项目文件"
        case .productLabel: return "产品铭牌参数"
        case .shippingDocs: return "项目铭牌与发货资料"
        case .powerModel: return "按参数生成电源型号"
        case .contractProduct: return "合同产品明细"
        case .menuColumns: return "栏目名称与显示"
        case .accounts: return "应收应付统计"
        case .systemSetting: return "网站标题与分页"
        case .user: return "账号与角色"
        case .role: return "角色权限配置"
        case .announcement: return "公告与通知"
        case .log: return "操作记录"
        case .backup: return "数据库状态、备份与切换"
        case .accountVault: return "账号密码保管"
        }
    }

    var fields: [AdminField] {
        switch self {
        case .customer:
            return [
                AdminField(key: "company_name", label: "客户名称", required: true, placeholder: "请输入客户名称"),
                AdminField(key: "saler", label: "业务经理", kind: .picker, optionSource: .users),
                AdminField(key: "address", label: "地址", kind: .multiline, placeholder: "选填"),
                AdminField(key: "tax_number", label: "税号", placeholder: "选填"),
                AdminField(key: "bank_name", label: "开户行", placeholder: "选填"),
                AdminField(key: "bank_account", label: "账号", placeholder: "选填"),
                AdminField(key: "bank_code", label: "开户行号", placeholder: "选填")
            ]
        case .product:
            return [
                AdminField(key: "productcategory", label: "产品名称", kind: .picker, required: true, optionSource: .categories),
                AdminField(key: "model", label: "产品型号", required: true, placeholder: "如：KLD-500"),
                AdminField(key: "unit", label: "单位", placeholder: "如：台、Pic"),
                AdminField(key: "warehouse", label: "仓库", kind: .picker, required: true, optionSource: .warehouses),
                AdminField(key: "description", label: "产品描述", kind: .multiline, placeholder: "选填")
            ]
        case .productCategory:
            return [
                AdminField(key: "name", label: "分类名称", required: true, placeholder: "请输入分类名称"),
                AdminField(key: "description", label: "描述", placeholder: "选填")
            ]
        case .warehouse:
            return [
                AdminField(key: "name", label: "仓库名称", required: true, placeholder: "请输入仓库名称"),
                AdminField(key: "address", label: "仓库地址", placeholder: "请输入仓库地址")
            ]
        case .department:
            return [
                AdminField(key: "title", label: "部门名称", required: true, placeholder: "请输入部门名称"),
                AdminField(key: "description", label: "部门描述", kind: .multiline, placeholder: "选填")
            ]
        case .user:
            return [
                AdminField(key: "username", label: "姓名", required: true, placeholder: "请输入姓名"),
                AdminField(key: "gender", label: "性别", kind: .picker,
                           options: [AdminOption(id: "1", label: "男", intValue: 1),
                                     AdminOption(id: "2", label: "女", intValue: 2)]),
                AdminField(key: "id_number", label: "身份证号", required: true, placeholder: "请输入身份证号"),
                AdminField(key: "phone", label: "手机", required: true, placeholder: "请输入手机号"),
                AdminField(key: "create_date", label: "入职时间", kind: .date, required: true),
                AdminField(key: "department", label: "所属部门", kind: .picker, required: true, optionSource: .departments),
                AdminField(key: "role", label: "所属角色", kind: .picker, required: true, optionSource: .roles),
                AdminField(key: "password", label: "密码", kind: .secure, placeholder: "编辑时留空则不修改"),
                AdminField(key: "address", label: "地址", kind: .multiline, placeholder: "选填")
            ]
        case .role:
            return [
                AdminField(key: "key", label: "角色标识", required: true, placeholder: "如：sales2", readOnlyOnEdit: true),
                AdminField(key: "name", label: "角色名称", required: true, placeholder: "如：销售组长")
            ]
        case .announcement:
            return [
                AdminField(key: "title", label: "标题", required: true, placeholder: "请输入公告标题"),
                AdminField(key: "kind", label: "类型", kind: .picker,
                           options: [AdminOption(id: "1", label: "公告", intValue: 1),
                                     AdminOption(id: "2", label: "通知", intValue: 2)]),
                AdminField(key: "is_top", label: "置顶", kind: .toggle),
                AdminField(key: "is_active", label: "发布", kind: .toggle),
                AdminField(key: "content", label: "内容", kind: .multiline, required: true, placeholder: "请输入公告内容")
            ]
        case .accountVault:
            return [
                AdminField(key: "category", label: "分类", placeholder: "选填，如：银行、邮箱"),
                AdminField(key: "name", label: "平台名称", required: true, placeholder: "请输入平台名称"),
                AdminField(key: "url", label: "网址", placeholder: "选填"),
                AdminField(key: "account", label: "登录账号", placeholder: "选填"),
                AdminField(key: "password", label: "登录密码", kind: .secure, placeholder: "选填"),
                AdminField(key: "remark", label: "备注", kind: .multiline, placeholder: "选填")
            ]
        case .shippingDocs:
            return [
                AdminField(key: "plan", label: "项目/产品", kind: .picker, required: true, optionSource: .plans),
                AdminField(key: "content", label: "铭牌内容", kind: .multiline, placeholder: "选填"),
                AdminField(key: "order_number", label: "合同顺序号", placeholder: "选填"),
                AdminField(key: "power", label: "功率", placeholder: "选填"),
                AdminField(key: "frequency", label: "频率", placeholder: "选填"),
                AdminField(key: "factory_date", label: "出厂日期", kind: .date)
            ]
        case .menuColumns:
            return [
                AdminField(key: "title", label: "栏目名称", required: true, placeholder: "请输入栏目名称"),
                AdminField(key: "is_visible", label: "显示", kind: .toggle)
            ]
        default:
            return []
        }
    }

    var canCreate: Bool {
        switch self {
        case .customer, .product, .productCategory, .warehouse, .department,
             .shippingDocs, .user, .role, .announcement, .accountVault:
            return true
        default:
            return false
        }
    }

    var canEdit: Bool {
        if case .menuColumns = self { return true }
        return canCreate
    }

    var canDelete: Bool {
        switch self {
        case .customer, .product, .productCategory, .warehouse, .department,
             .shippingDocs, .user, .role, .announcement, .accountVault:
            return true
        default:
            return false
        }
    }

    var crudEndpoint: String? {
        canCreate ? endpoint : nil
    }
}
