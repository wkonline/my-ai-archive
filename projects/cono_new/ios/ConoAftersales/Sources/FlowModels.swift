import Foundation

// MARK: - 产品档案

struct ProductArchiveRecord: Decodable, Identifiable, Hashable {
    let id: Int
    let productcategory: Int
    let product: Int
    let serialNumber: String
    let handler: Int
    let handlerName: String?
    let stockDate: String
    let status: Int
    let statusDisplay: String?
    let locationType: Int
    let locationTypeDisplay: String?
    let customer: Int?
    let customerName: String?
    let isSuperseded: Bool
    let supersededBySerial: String?
    let isActive: Bool
    let productcategoryName: String?
    let productModel: String?

    enum CodingKeys: String, CodingKey {
        case id, productcategory, product, serialNumber = "serial_number",
             handler, handlerName = "handler_name", stockDate = "stock_date",
             status, statusDisplay = "status_display", locationType = "location_type",
             locationTypeDisplay = "location_type_display", customer,
             customerName = "customer_name", isSuperseded = "is_superseded",
             supersededBySerial = "superseded_by_serial", isActive = "is_active",
             productcategoryName = "productcategory_name", productModel = "product_model"
    }

    var activeActionTitle: String {
        isActive ? "停用" : "启用"
    }

    var activeActionIcon: String {
        isActive ? "eye.slash" : "eye"
    }
}

struct ProductArchivePayload: Encodable {
    let productcategory: Int
    let product: Int
    let serialNumber: String
    let handler: Int
    let stockDate: String
    let status: Int
    let locationType: Int
    let customer: Int?

    enum CodingKeys: String, CodingKey {
        case productcategory, product, serialNumber = "serial_number",
             handler, stockDate = "stock_date", status,
             locationType = "location_type", customer
    }
}

struct FlowArchiveOption: Decodable, Identifiable, Hashable {
    let id: Int
    let serialNumber: String
    let productModel: String?
    let productcategoryName: String?

    enum CodingKeys: String, CodingKey {
        case id
        case serialNumber = "serial_number"
        case productModel = "product_model"
        case productcategoryName = "productcategory_name"
    }
}

// MARK: - 寄出登记

struct FlowOutRecord: Decodable, Identifiable, Hashable {
    let id: Int
    let flowNumber: String
    let archiveSerial: String?
    let productcategoryName: String?
    let productModel: String?
    let customer: Int
    let customerName: String?
    let customerAddress: String?
    let contactName: String?
    let contactPhone: String?
    let shipDate: String
    let expressCompany: String?
    let expressNumber: String?
    let expectedReturnDate: String?
    let situation: String?
    let status: Int
    let statusDisplay: String?
    let returned: Bool

    enum CodingKeys: String, CodingKey {
        case id, flowNumber = "flow_number", archiveSerial = "archive_serial",
             productcategoryName = "productcategory_name",
             productModel = "product_model", customer, customerName = "customer_name",
             customerAddress = "customer_address", contactName = "contact_name",
             contactPhone = "contact_phone", shipDate = "ship_date",
             expressCompany = "express_company", expressNumber = "express_number",
             expectedReturnDate = "expected_return_date", situation, status,
             statusDisplay = "status_display", returned
    }
}

struct FlowOutPayload: Encodable {
    let flowNumber: String
    let archive: Int
    let customer: Int
    let customerAddress: String?
    let contactName: String?
    let contactPhone: String?
    let shipDate: String
    let expressCompany: String?
    let expressNumber: String?
    let expectedReturnDate: String?
    let situation: String?

    enum CodingKeys: String, CodingKey {
        case flowNumber = "flow_number", archive, customer,
             customerAddress = "customer_address",
             contactName = "contact_name", contactPhone = "contact_phone",
             shipDate = "ship_date", expressCompany = "express_company",
             expressNumber = "express_number", expectedReturnDate = "expected_return_date",
             situation
    }
}

struct FlowPendingOption: Decodable, Identifiable, Hashable {
    let id: Int
    let flowNumber: String
    let customerName: String?
    let serialNumber: String
    let productModel: String?
    let productcategoryName: String?
    let shipDate: String
    let expressNumber: String?
    let situation: String?

    enum CodingKeys: String, CodingKey {
        case id, flowNumber = "flow_number", customerName = "customer_name",
             serialNumber = "serial_number", productModel = "product_model",
             productcategoryName = "productcategory_name", shipDate = "ship_date",
             expressNumber = "express_number", situation
    }
}

// MARK: - 返回登记

struct FlowReturnRecord: Decodable, Identifiable, Hashable {
    let id: Int
    let flowNumber: String?
    let snapshotSerial: String
    let snapshotModel: String?
    let actualReturnDate: String
    let isBoardSwapped: Bool
    let newArchiveSerial: String?
    let resultStatus: Int
    let resultStatusDisplay: String?
    let serviceNumber: String?
    let customerName: String?
    let archiveSerial: String?
    let productcategoryName: String?

    enum CodingKeys: String, CodingKey {
        case id, flowNumber = "flow_number", snapshotSerial = "snapshot_serial",
             snapshotModel = "snapshot_model",
             actualReturnDate = "actual_return_date", isBoardSwapped = "is_board_swapped",
             newArchiveSerial = "new_archive_serial", resultStatus = "result_status",
             resultStatusDisplay = "result_status_display", serviceNumber = "service_number",
             customerName = "customer_name", archiveSerial = "archive_serial",
             productcategoryName = "productcategory_name"
    }
}

struct FlowReturnPayload: Encodable {
    let flowOut: Int
    let actualReturnDate: String
    let isBoardSwapped: Bool
    let newProductcategory: Int?
    let newProduct: Int?
    let newHandler: Int?
    let newSerialNumber: String?
    let resultStatus: Int

    enum CodingKeys: String, CodingKey {
        case flowOut = "flow_out", actualReturnDate = "actual_return_date",
             isBoardSwapped = "is_board_swapped", newProductcategory = "new_productcategory",
             newProduct = "new_product", newHandler = "new_handler",
             newSerialNumber = "new_serial_number", resultStatus = "result_status"
    }
}

// MARK: - 筛选条件

struct FlowFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var keyword = ""
    var status: Int?

    var isActive: Bool {
        startDate != nil || endDate != nil || !keyword.isEmpty || status != nil
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate, let endDate {
            items.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: startDate)))
            items.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: endDate)))
        }
        if !keyword.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: keyword))
        }
        if let status {
            items.append(URLQueryItem(name: "status", value: "\(status)"))
        }
        return items
    }
}

enum ArchiveStatusFilter: Int, CaseIterable, Identifiable, Hashable {
    case all = 0, inStock = 1, inCustomer = 2, underRepair = 3, keptByCustomer = 4

    var id: Int { rawValue }
    var title: String {
        switch self {
        case .all: return "全部"
        case .inStock: return "公司库存"
        case .inCustomer: return "客户试用中"
        case .underRepair: return "维修中"
        case .keptByCustomer: return "客户留用"
        }
    }
}

struct FlowStatusLogRecord: Decodable, Identifiable {
    let id: Int
    let archiveSerial: String?
    let operatorName: String?
    let remark: String?
    let createTime: String?

    enum CodingKeys: String, CodingKey {
        case id, archiveSerial = "archive_serial", operatorName = "operator_name",
             remark, createTime = "create_time"
    }
}

