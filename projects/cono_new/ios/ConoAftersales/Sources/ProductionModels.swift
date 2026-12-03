import Foundation

struct ContractOption: Decodable, Identifiable, Hashable {
    let id: Int
    let contractNumber: String
    let customer: Int?
    let customerName: String?

    enum CodingKeys: String, CodingKey {
        case id
        case contractNumber = "contract_number"
        case customer
        case customerName = "customer_name"
    }
}

struct PlanRecord: Decodable, Identifiable {
    let id: Int
    let contract: Int?
    let reserveBatch: Int?
    let reserveCode: String?
    let planNumber: String?
    let customerName: String?
    let productcategory: Int?
    let product: Int?
    let productcategoryName: String?
    let productModel: String?
    let quantity: Int
    let unit: Int
    let unitDisplay: String?
    let configuration: String?
    let effectiveDate: String
    let deliveryDate: String
    let completedStatus: Int
    let completedStatusDisplay: String?
    let productionManName: String?
    let taskedQuantity: Int?
    let deliveredQuantity: Int?
    let isTempPlan: Bool?

    enum CodingKeys: String, CodingKey {
        case id
        case contract
        case reserveBatch = "reserve_batch"
        case reserveCode = "reserve_code"
        case planNumber = "plan_number"
        case customerName = "customer_name"
        case productcategory
        case product
        case productcategoryName = "productcategory_name"
        case productModel = "product_model"
        case quantity
        case unit
        case unitDisplay = "unit_display"
        case configuration
        case effectiveDate = "effective_date"
        case deliveryDate = "delivery_date"
        case completedStatus = "completed_status"
        case completedStatusDisplay = "completed_status_display"
        case productionManName = "production_man_name"
        case taskedQuantity = "tasked_quantity"
        case deliveredQuantity = "delivered_quantity"
        case isTempPlan = "is_temp_plan"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        contract = try? container.decode(Int.self, forKey: .contract)
        reserveBatch = try? container.decode(Int.self, forKey: .reserveBatch)
        reserveCode = try? container.decode(String.self, forKey: .reserveCode)
        planNumber = try? container.decode(String.self, forKey: .planNumber)
        customerName = try? container.decode(String.self, forKey: .customerName)
        productcategory = try? container.decode(Int.self, forKey: .productcategory)
        product = try? container.decode(Int.self, forKey: .product)
        productcategoryName = try? container.decode(String.self, forKey: .productcategoryName)
        productModel = try? container.decode(String.self, forKey: .productModel)
        quantity = (try? container.decodeFlexibleInt(forKey: .quantity)) ?? 0
        unit = (try? container.decodeFlexibleInt(forKey: .unit)) ?? 1
        unitDisplay = try? container.decode(String.self, forKey: .unitDisplay)
        configuration = try? container.decode(String.self, forKey: .configuration)
        effectiveDate = (try? container.decode(String.self, forKey: .effectiveDate)) ?? ""
        deliveryDate = (try? container.decode(String.self, forKey: .deliveryDate)) ?? ""
        completedStatus = (try? container.decodeFlexibleInt(forKey: .completedStatus)) ?? 1
        completedStatusDisplay = try? container.decode(String.self, forKey: .completedStatusDisplay)
        productionManName = try? container.decode(String.self, forKey: .productionManName)
        taskedQuantity = container.decodeFlexibleIntIfPresent(forKey: .taskedQuantity)
        deliveredQuantity = container.decodeFlexibleIntIfPresent(forKey: .deliveredQuantity)
        isTempPlan = try? container.decode(Bool.self, forKey: .isTempPlan)
    }

    var statusText: String {
        completedStatusDisplay ?? PlanStatus.text(for: completedStatus)
    }

    var statusColorName: String {
        PlanStatus.colorName(for: completedStatus)
    }
}

enum PlanStatus {
    static func text(for value: Int) -> String {
        switch value {
        case 1: return "待排产"
        case 2: return "生产中"
        case 4: return "部分完成"
        case 3: return "已完成"
        default: return "未知"
        }
    }

    static func colorName(for value: Int) -> String {
        switch value {
        case 1: return "red"
        case 2: return "orange"
        case 4: return "pink"
        case 3: return "green"
        default: return "gray"
        }
    }
}

struct PlanPayload: Encodable {
    let contract: Int?
    let reserveBatch: Int?
    let reserveCodeInput: String?
    let productcategory: Int
    let product: Int
    let quantity: Int
    let unit: Int
    let configuration: String
    let effectiveDate: String
    let deliveryDate: String
    let quantityReason: String?

    enum CodingKeys: String, CodingKey {
        case contract
        case reserveBatch = "reserve_batch"
        case reserveCodeInput = "reserve_code_input"
        case productcategory
        case product
        case quantity
        case unit
        case configuration
        case effectiveDate = "effective_date"
        case deliveryDate = "delivery_date"
        case quantityReason = "quantity_reason"
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        if let contract { try container.encode(contract, forKey: .contract) }
        if let reserveBatch { try container.encode(reserveBatch, forKey: .reserveBatch) }
        if let reserveCodeInput, !reserveCodeInput.isEmpty {
            try container.encode(reserveCodeInput, forKey: .reserveCodeInput)
        }
        try container.encode(productcategory, forKey: .productcategory)
        try container.encode(product, forKey: .product)
        try container.encode(quantity, forKey: .quantity)
        try container.encode(unit, forKey: .unit)
        try container.encode(configuration, forKey: .configuration)
        try container.encode(effectiveDate, forKey: .effectiveDate)
        try container.encode(deliveryDate, forKey: .deliveryDate)
        if let quantityReason, !quantityReason.isEmpty {
            try container.encode(quantityReason, forKey: .quantityReason)
        }
    }
}

struct PlanFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var contractNumber = ""
    var keyword = ""
    var status: Int?

    var isActive: Bool {
        startDate != nil || endDate != nil || !contractNumber.isEmpty || !keyword.isEmpty || status != nil
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate, let endDate {
            items.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: startDate)))
            items.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: endDate)))
        }
        if !contractNumber.isEmpty {
            items.append(URLQueryItem(name: "contract_number", value: contractNumber))
        }
        if !keyword.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: keyword))
        }
        if let status {
            items.append(URLQueryItem(name: "completed_status", value: String(status)))
        }
        return items
    }
}

struct PendingContract: Decodable, Identifiable {
    let value: String
    let label: String
    let isTemp: Bool
    let customerName: String?
    let planCount: Int

    var id: String { value }

    enum CodingKeys: String, CodingKey {
        case value, label
        case isTemp = "is_temp"
        case customerName = "customer_name"
        case planCount = "plan_count"
    }

    init(value: String, label: String, isTemp: Bool, customerName: String?, planCount: Int) {
        self.value = value
        self.label = label
        self.isTemp = isTemp
        self.customerName = customerName
        self.planCount = planCount
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        if let intValue = try? container.decode(Int.self, forKey: .value) {
            value = String(intValue)
        } else {
            value = try container.decode(String.self, forKey: .value)
        }
        label = try container.decode(String.self, forKey: .label)
        isTemp = (try? container.decode(Bool.self, forKey: .isTemp)) ?? false
        customerName = try? container.decode(String.self, forKey: .customerName)
        planCount = (try? container.decode(Int.self, forKey: .planCount)) ?? 0
    }
}

struct PendingContractResponse: Decodable {
    let results: [PendingContract]
    let total: Int
}

struct PendingProduct: Decodable, Identifiable {
    let planID: Int
    let productcategory: String?
    let product: String?
    let planQuantity: Int?
    let taskedQuantity: Int?
    let remainingQuantity: Int?

    var id: Int { planID }

    enum CodingKeys: String, CodingKey {
        case planID = "plan_id"
        case productcategory
        case product
        case planQuantity = "plan_quantity"
        case taskedQuantity = "tasked_quantity"
        case remainingQuantity = "remaining_quantity"
    }
}

struct PendingProductResponse: Decodable {
    let results: [PendingProduct]
}

struct TaskRecord: Decodable, Identifiable {
    let id: Int
    let contract: Int?
    let date: String
    let productcategory: String?
    let product: String?
    let quantity: Int?
    let productionMan: Int?
    let productionManName: String?
    let planNumber: String?
    let customerName: String?
    let planQuantity: Int?
    let isTempPlan: Bool?
    let configuration: String?

    enum CodingKeys: String, CodingKey {
        case id, contract, date, productcategory, product, quantity
        case productionMan = "production_man"
        case productionManName = "production_man_name"
        case planNumber = "plan_number"
        case customerName = "customer_name"
        case planQuantity = "plan_quantity"
        case isTempPlan = "is_temp_plan"
        case configuration
    }
}

struct TaskPayload: Encodable {
    let contract: Int
    let date: String
    let productcategory: String
    let product: String
    let quantity: Int
}

struct TaskFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var contractNumber = ""
    var keyword = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !contractNumber.isEmpty || !keyword.isEmpty
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate, let endDate {
            items.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: startDate)))
            items.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: endDate)))
        }
        if !contractNumber.isEmpty {
            items.append(URLQueryItem(name: "contract_number", value: contractNumber))
        }
        if !keyword.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: keyword))
        }
        return items
    }
}

struct DeliveryRecord: Decodable, Identifiable {
    let id: Int
    let customer: Int?
    let date: String
    let contract: Int?
    let productcategory: String?
    let product: String?
    let quantity: Int?
    let deliveryMan: Int?
    let deliveryManName: String?
    let customerName: String?
    let contractNumber: String?
    let contractId: Int?
    let planQuantity: Int?
    let contactPerson: String?
    let phone: String?
    let address: String?

    enum CodingKeys: String, CodingKey {
        case id, customer, date, contract, productcategory, product, quantity
        case deliveryMan = "delivery_man"
        case deliveryManName = "delivery_man_name"
        case customerName = "customer_name"
        case contractNumber = "contract_number"
        case contractId = "contract_id"
        case planQuantity = "plan_quantity"
        case contactPerson = "contact_person"
        case phone, address
    }
}

struct DeliveryFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var customerName = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !customerName.isEmpty
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate, let endDate {
            items.append(URLQueryItem(name: "start_date", value: DateOnly.string(from: startDate)))
            items.append(URLQueryItem(name: "end_date", value: DateOnly.string(from: endDate)))
        }
        if !customerName.isEmpty {
            items.append(URLQueryItem(name: "customer_name", value: customerName))
        }
        return items
    }
}

struct DeliveryContact: Decodable, Identifiable {
    let name: String
    let phone: String?
    let title: String?
    let isPrimary: Bool?

    var id: String { name + (phone ?? "") }

    enum CodingKeys: String, CodingKey {
        case name, phone, title
        case isPrimary = "is_primary"
    }
}

struct DeliveryItem: Decodable, Identifiable {
    let plan: Int
    let productcategory: String?
    let product: String?
    let unit: String?
    let quantity: Int?
    let delivered: Int?
    let remaining: Int?
    let completedStatus: Int?

    var id: Int { plan }

    enum CodingKeys: String, CodingKey {
        case plan, productcategory, product, unit, quantity, delivered, remaining
        case completedStatus = "completed_status"
    }
}

struct DeliveryContractData: Decodable {
    let contract: Int
    let contractNumber: String
    let customer: Int?
    let customerName: String?
    let contactPerson: String?
    let phone: String?
    let address: String?
    let contacts: [DeliveryContact]
    let items: [DeliveryItem]

    enum CodingKeys: String, CodingKey {
        case contract
        case contractNumber = "contract_number"
        case customer
        case customerName = "customer_name"
        case contactPerson = "contact_person"
        case phone, address, contacts, items
    }
}

struct DeliveryBatchItem: Encodable {
    let plan: Int
    let quantity: Int
    let productcategory: String?
    let product: String?
}

struct DeliveryBatchPayload: Encodable {
    let customer: Int
    let contract: Int
    let date: String
    let receiver: String
    let receiverPhone: String
    let receiverAddress: String
    let saveAsContact: Bool
    let items: [DeliveryBatchItem]

    enum CodingKeys: String, CodingKey {
        case customer, contract, date, receiver, items
        case receiverPhone = "receiver_phone"
        case receiverAddress = "receiver_address"
        case saveAsContact = "save_as_contact"
    }
}

struct DeliveryPayload: Encodable {
    let customer: Int
    let contract: Int
    let date: String
    let productcategory: String
    let product: String
    let quantity: Int
    let receiver: String
    let receiverPhone: String
    let receiverAddress: String
    let saveAsContact: Bool

    enum CodingKeys: String, CodingKey {
        case customer, contract, date, productcategory, product, quantity, receiver
        case receiverPhone = "receiver_phone"
        case receiverAddress = "receiver_address"
        case saveAsContact = "save_as_contact"
    }
}

struct DeliveryDraftItem: Identifiable {
    let plan: Int
    let productcategory: String
    let product: String
    let unit: String
    let planQuantity: Int
    let delivered: Int
    let remaining: Int
    let maxSend: Int
    var send: Int

    var id: Int { plan }
}
