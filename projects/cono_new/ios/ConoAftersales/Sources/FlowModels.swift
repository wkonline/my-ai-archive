import Foundation

struct UserOption: Decodable, Identifiable, Hashable {
    let id: Int
    let username: String

    var displayName: String { username }
}

struct ArchiveRecord: Decodable, Identifiable {
    let id: Int
    let productcategory: Int?
    let product: Int?
    let serialNumber: String
    let handler: Int?
    let stockDate: String
    let status: Int
    let locationType: Int
    let customer: Int?
    let isSuperseded: Bool
    let supersededBy: Int?
    let isActive: Bool
    let productcategoryName: String?
    let productModel: String?
    let handlerName: String?
    let customerName: String?
    let statusDisplay: String?
    let locationTypeDisplay: String?
    let supersededBySerial: String?

    enum CodingKeys: String, CodingKey {
        case id
        case productcategory
        case product
        case serialNumber = "serial_number"
        case handler
        case stockDate = "stock_date"
        case status
        case locationType = "location_type"
        case customer
        case isSuperseded = "is_superseded"
        case supersededBy = "superseded_by"
        case isActive = "is_active"
        case productcategoryName = "productcategory_name"
        case productModel = "product_model"
        case handlerName = "handler_name"
        case customerName = "customer_name"
        case statusDisplay = "status_display"
        case locationTypeDisplay = "location_type_display"
        case supersededBySerial = "superseded_by_serial"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        productcategory = container.decodeFlexibleIntIfPresent(forKey: .productcategory)
        product = container.decodeFlexibleIntIfPresent(forKey: .product)
        serialNumber = (try? container.decode(String.self, forKey: .serialNumber)) ?? ""
        handler = container.decodeFlexibleIntIfPresent(forKey: .handler)
        stockDate = (try? container.decode(String.self, forKey: .stockDate)) ?? ""
        status = (try? container.decodeFlexibleInt(forKey: .status)) ?? 1
        locationType = (try? container.decodeFlexibleInt(forKey: .locationType)) ?? 1
        customer = container.decodeFlexibleIntIfPresent(forKey: .customer)
        isSuperseded = (try? container.decode(Bool.self, forKey: .isSuperseded)) ?? false
        supersededBy = container.decodeFlexibleIntIfPresent(forKey: .supersededBy)
        isActive = (try? container.decode(Bool.self, forKey: .isActive)) ?? true
        productcategoryName = try? container.decode(String.self, forKey: .productcategoryName)
        productModel = try? container.decode(String.self, forKey: .productModel)
        handlerName = try? container.decode(String.self, forKey: .handlerName)
        customerName = try? container.decode(String.self, forKey: .customerName)
        statusDisplay = try? container.decode(String.self, forKey: .statusDisplay)
        locationTypeDisplay = try? container.decode(String.self, forKey: .locationTypeDisplay)
        supersededBySerial = try? container.decode(String.self, forKey: .supersededBySerial)
    }

    var statusText: String {
        statusDisplay ?? ArchiveStatus.text(for: status)
    }

    var locationText: String {
        if let customerName, !customerName.isEmpty {
            return "客户：\(customerName)"
        }
        return locationTypeDisplay ?? (locationType == 2 ? "客户" : "公司")
    }
}

enum ArchiveStatus {
    static func text(for value: Int) -> String {
        switch value {
        case 1: return "公司库存"
        case 2: return "客户试用中"
        case 3: return "维修中"
        case 4: return "客户留用"
        default: return "未知"
        }
    }

    static func colorName(for value: Int) -> String {
        switch value {
        case 1: return "green"
        case 2: return "orange"
        case 3: return "red"
        case 4: return "gray"
        default: return "gray"
        }
    }
}

struct ArchiveFilters: Equatable {
    var serialNumber = ""
    var productModel = ""
    var customerName = ""
    var status: Int?
    var includeInactive = false

    var isActive: Bool {
        !serialNumber.isEmpty || !productModel.isEmpty || !customerName.isEmpty
            || status != nil || includeInactive
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if !serialNumber.isEmpty { items.append(URLQueryItem(name: "serial_number", value: serialNumber)) }
        if !productModel.isEmpty { items.append(URLQueryItem(name: "product_model", value: productModel)) }
        if !customerName.isEmpty { items.append(URLQueryItem(name: "customer_name", value: customerName)) }
        if let status { items.append(URLQueryItem(name: "status", value: String(status))) }
        if includeInactive { items.append(URLQueryItem(name: "include_inactive", value: "1")) }
        return items
    }
}

struct ArchivePayload: Encodable {
    let productcategory: Int
    let product: Int
    let serialNumber: String
    let handler: Int
    let stockDate: String
    let status: Int
    let locationType: Int
    let customer: Int?

    enum CodingKeys: String, CodingKey {
        case productcategory
        case product
        case serialNumber = "serial_number"
        case handler
        case stockDate = "stock_date"
        case status
        case locationType = "location_type"
        case customer
    }
}

struct ArchiveLog: Decodable, Identifiable {
    let id: Int
    let date: String?
    let operatorName: String?
    let remark: String?
    let fromStatus: Int?
    let toStatus: Int?

    enum CodingKeys: String, CodingKey {
        case id
        case date
        case operatorName = "operator_name"
        case remark
        case fromStatus = "from_status"
        case toStatus = "to_status"
    }
}

struct ArchiveTransition: Decodable, Identifiable {
    let id: Int
    let date: String?
    let oldSerial: String?
    let newSerial: String?
    let operatorName: String?

    enum CodingKeys: String, CodingKey {
        case id
        case date
        case oldSerial = "old_serial"
        case newSerial = "new_serial"
        case operatorName = "operator_name"
    }
}

struct ArchiveOption: Decodable, Identifiable, Hashable {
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

struct FlowOutRecord: Decodable, Identifiable {
    let id: Int
    let flowNumber: String
    let archive: Int?
    let archiveSerial: String?
    let productcategoryName: String?
    let productModel: String?
    let customer: Int?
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
    let returned: Bool?

    enum CodingKeys: String, CodingKey {
        case id
        case flowNumber = "flow_number"
        case archive
        case archiveSerial = "archive_serial"
        case productcategoryName = "productcategory_name"
        case productModel = "product_model"
        case customer
        case customerName = "customer_name"
        case customerAddress = "customer_address"
        case contactName = "contact_name"
        case contactPhone = "contact_phone"
        case shipDate = "ship_date"
        case expressCompany = "express_company"
        case expressNumber = "express_number"
        case expectedReturnDate = "expected_return_date"
        case situation
        case status
        case statusDisplay = "status_display"
        case returned
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        flowNumber = (try? container.decode(String.self, forKey: .flowNumber)) ?? ""
        archive = container.decodeFlexibleIntIfPresent(forKey: .archive)
        archiveSerial = try? container.decode(String.self, forKey: .archiveSerial)
        productcategoryName = try? container.decode(String.self, forKey: .productcategoryName)
        productModel = try? container.decode(String.self, forKey: .productModel)
        customer = container.decodeFlexibleIntIfPresent(forKey: .customer)
        customerName = try? container.decode(String.self, forKey: .customerName)
        customerAddress = try? container.decode(String.self, forKey: .customerAddress)
        contactName = try? container.decode(String.self, forKey: .contactName)
        contactPhone = try? container.decode(String.self, forKey: .contactPhone)
        shipDate = (try? container.decode(String.self, forKey: .shipDate)) ?? ""
        expressCompany = try? container.decode(String.self, forKey: .expressCompany)
        expressNumber = try? container.decode(String.self, forKey: .expressNumber)
        expectedReturnDate = try? container.decode(String.self, forKey: .expectedReturnDate)
        situation = try? container.decode(String.self, forKey: .situation)
        status = (try? container.decodeFlexibleInt(forKey: .status)) ?? 1
        statusDisplay = try? container.decode(String.self, forKey: .statusDisplay)
        returned = try? container.decode(Bool.self, forKey: .returned)
    }

    var statusText: String {
        statusDisplay ?? (status == 2 ? "已返回" : "在客户处")
    }
}

struct FlowOutFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var flowNumber = ""
    var customerName = ""
    var status: Int?

    var isActive: Bool {
        startDate != nil || endDate != nil || !flowNumber.isEmpty
            || !customerName.isEmpty || status != nil
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate, let endDate {
            items.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: startDate)))
            items.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: endDate)))
        }
        if !flowNumber.isEmpty { items.append(URLQueryItem(name: "flow_number", value: flowNumber)) }
        if !customerName.isEmpty { items.append(URLQueryItem(name: "customer_name", value: customerName)) }
        if let status { items.append(URLQueryItem(name: "status", value: String(status))) }
        return items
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
    let expectedReturnDate: String?
    let expressCompany: String?
    let expressNumber: String?
    let situation: String?

    enum CodingKeys: String, CodingKey {
        case flowNumber = "flow_number"
        case archive
        case customer
        case customerAddress = "customer_address"
        case contactName = "contact_name"
        case contactPhone = "contact_phone"
        case shipDate = "ship_date"
        case expectedReturnDate = "expected_return_date"
        case expressCompany = "express_company"
        case expressNumber = "express_number"
        case situation
    }
}

struct FlowOutOption: Decodable, Identifiable, Hashable {
    let id: Int
    let flowNumber: String
    let customerName: String?
    let archiveId: Int?
    let serialNumber: String?
    let productModel: String?
    let productcategoryName: String?
    let shipDate: String?
    let expressNumber: String?
    let situation: String?

    enum CodingKeys: String, CodingKey {
        case id
        case flowNumber = "flow_number"
        case customerName = "customer_name"
        case archiveId = "archive_id"
        case serialNumber = "serial_number"
        case productModel = "product_model"
        case productcategoryName = "productcategory_name"
        case shipDate = "ship_date"
        case expressNumber = "express_number"
        case situation
    }
}

struct FlowReturnRecord: Decodable, Identifiable {
    let id: Int
    let flowOut: Int?
    let flowNumber: String?
    let customerName: String?
    let archiveSerial: String?
    let productcategoryName: String?
    let snapshotSerial: String?
    let snapshotModel: String?
    let actualReturnDate: String?
    let isBoardSwapped: Bool
    let newArchiveSerial: String?
    let resultStatus: Int
    let resultStatusDisplay: String?
    let serviceNumber: String?

    enum CodingKeys: String, CodingKey {
        case id
        case flowOut = "flow_out"
        case flowNumber = "flow_number"
        case customerName = "customer_name"
        case archiveSerial = "archive_serial"
        case productcategoryName = "productcategory_name"
        case snapshotSerial = "snapshot_serial"
        case snapshotModel = "snapshot_model"
        case actualReturnDate = "actual_return_date"
        case isBoardSwapped = "is_board_swapped"
        case newArchiveSerial = "new_archive_serial"
        case resultStatus = "result_status"
        case resultStatusDisplay = "result_status_display"
        case serviceNumber = "service_number"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        flowOut = container.decodeFlexibleIntIfPresent(forKey: .flowOut)
        flowNumber = try? container.decode(String.self, forKey: .flowNumber)
        customerName = try? container.decode(String.self, forKey: .customerName)
        archiveSerial = try? container.decode(String.self, forKey: .archiveSerial)
        productcategoryName = try? container.decode(String.self, forKey: .productcategoryName)
        snapshotSerial = try? container.decode(String.self, forKey: .snapshotSerial)
        snapshotModel = try? container.decode(String.self, forKey: .snapshotModel)
        actualReturnDate = try? container.decode(String.self, forKey: .actualReturnDate)
        isBoardSwapped = (try? container.decode(Bool.self, forKey: .isBoardSwapped)) ?? false
        newArchiveSerial = try? container.decode(String.self, forKey: .newArchiveSerial)
        resultStatus = (try? container.decodeFlexibleInt(forKey: .resultStatus)) ?? 1
        resultStatusDisplay = try? container.decode(String.self, forKey: .resultStatusDisplay)
        serviceNumber = try? container.decode(String.self, forKey: .serviceNumber)
    }

    var resultText: String {
        resultStatusDisplay ?? (resultStatus == 2 ? "维修中" : "公司库存")
    }
}

struct FlowReturnFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var flowNumber = ""
    var customerName = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !flowNumber.isEmpty || !customerName.isEmpty
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate, let endDate {
            items.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: startDate)))
            items.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: endDate)))
        }
        if !flowNumber.isEmpty { items.append(URLQueryItem(name: "flow_number", value: flowNumber)) }
        if !customerName.isEmpty { items.append(URLQueryItem(name: "customer_name", value: customerName)) }
        return items
    }
}

struct FlowReturnPayload: Encodable {
    let flowOut: Int
    let actualReturnDate: String
    let isBoardSwapped: Bool
    let resultStatus: Int
    let newSerialNumber: String?
    let newProductcategory: Int?
    let newProduct: Int?
    let newHandler: Int?

    enum CodingKeys: String, CodingKey {
        case flowOut = "flow_out"
        case actualReturnDate = "actual_return_date"
        case isBoardSwapped = "is_board_swapped"
        case resultStatus = "result_status"
        case newSerialNumber = "new_serial_number"
        case newProductcategory = "new_productcategory"
        case newProduct = "new_product"
        case newHandler = "new_handler"
    }
}
