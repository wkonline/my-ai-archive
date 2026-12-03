import Foundation

struct Paginated<T: Decodable>: Decodable {
    let count: Int
    let next: String?
    let previous: String?
    let results: [T]
}

struct LoginResponse: Decodable {
    let access: String
    let refresh: String
    let expiresAt: Int64?
    let user: UserInfo
}

struct UserInfo: Codable {
    let id: Int
    let username: String
    let name: String?
    let role: String
    let roleDisplay: String?
    let permissions: [String]
}

struct CaptchaResponse: Decodable {
    let key: String
    let image: String
}

struct NextNumberResponse: Decodable {
    let serviceNumber: String
}

struct CustomerContact: Codable, Identifiable, Hashable {
    let id: Int?
    let name: String
    let phone: String?
    let title: String?
    let isPrimary: Bool?
    let remark: String?
}

struct Customer: Codable, Identifiable, Hashable {
    let id: Int
    let companyName: String
    let address: String?
    let phone: String?
    let contactPerson: String?
    let contacts: [CustomerContact]?

    init(
        id: Int,
        companyName: String,
        address: String? = nil,
        phone: String? = nil,
        contactPerson: String? = nil,
        contacts: [CustomerContact]? = nil
    ) {
        self.id = id
        self.companyName = companyName
        self.address = address
        self.phone = phone
        self.contactPerson = contactPerson
        self.contacts = contacts
    }
}

struct ProductCategory: Codable, Identifiable, Hashable {
    let id: Int
    let name: String
    let description: String?
}

struct Product: Codable, Identifiable, Hashable {
    let id: Int
    let model: String
    let productcategory: Int?
    let categoryName: String?
}

struct Service: Codable, Identifiable, Hashable {
    let id: Int
    let serviceNumber: String
    let customer: Int
    let customerName: String?
    let productcategory: Int?
    let productcategoryName: String?
    let product: Int?
    let productModel: String?
    let productNumber: String?
    let warranty: Int
    let warrantyDisplay: String?
    let warrantyEnd: Int?
    let warrantyEndDisplay: String?
    let returnStatus: Int?
    let returnStatusDisplay: String?
    let date: String
    let repairman: Int?
    let repairmanName: String?
    let description: String?
}

struct ServicePayload: Encodable {
    let customer: Int
    let productcategory: Int
    let product: Int
    let serviceNumber: String?
    let productNumber: String
    let warranty: Int
    let date: String
    let description: String

    enum CodingKeys: String, CodingKey {
        case customer
        case productcategory
        case product
        case serviceNumber = "service_number"
        case productNumber = "product_number"
        case warranty
        case date
        case description
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(customer, forKey: .customer)
        try container.encode(productcategory, forKey: .productcategory)
        try container.encode(product, forKey: .product)
        if let serviceNumber, !serviceNumber.isEmpty {
            try container.encode(serviceNumber, forKey: .serviceNumber)
        }
        try container.encode(productNumber, forKey: .productNumber)
        try container.encode(warranty, forKey: .warranty)
        try container.encode(date, forKey: .date)
        try container.encode(description, forKey: .description)
    }
}

struct ServiceFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var customerName: String = ""
    var keyword: String = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !customerName.isEmpty || !keyword.isEmpty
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
        if !keyword.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: keyword))
        }
        return items
    }
}

struct ReturnProductFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var customerName: String = ""
    var serviceNumber: String = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !customerName.isEmpty || !serviceNumber.isEmpty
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
        if !serviceNumber.isEmpty {
            items.append(URLQueryItem(name: "service_number", value: serviceNumber))
        }
        return items
    }
}

struct ServiceDetailRecord: Decodable, Identifiable {
    let id: Int
    let customer: Int?
    let service: Int?
    let productcategory: Int?
    let product: Int?
    let repairman: Int?
    let faultText: String
    let faultReason: String
    let repairMethod: String
    let repairDate: String
    let customerName: String?
    let serviceNumber: String?
    let productcategoryName: String?
    let productModel: String?
    let repairmanName: String?

    enum CodingKeys: String, CodingKey {
        case id, customer, service, productcategory, product, repairman
        case faultText = "fault_text"
        case faultReason = "fault_reason"
        case repairMethod = "repair_method"
        case repairDate = "repair_date"
        case customerName = "customer_name"
        case serviceNumber = "service_number"
        case productcategoryName = "productcategory_name"
        case productModel = "product_model"
        case repairmanName = "repairman_name"
    }
}

struct ServiceDetailPayload: Encodable {
    let customer: Int
    let service: Int
    let productcategory: Int?
    let product: Int?
    let faultText: String
    let faultReason: String
    let repairMethod: String
    let repairDate: String

    enum CodingKeys: String, CodingKey {
        case customer, service, productcategory, product
        case faultText = "fault_text"
        case faultReason = "fault_reason"
        case repairMethod = "repair_method"
        case repairDate = "repair_date"
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(customer, forKey: .customer)
        try container.encode(service, forKey: .service)
        if let productcategory {
            try container.encode(productcategory, forKey: .productcategory)
        }
        if let product {
            try container.encode(product, forKey: .product)
        }
        try container.encode(faultText, forKey: .faultText)
        try container.encode(faultReason, forKey: .faultReason)
        try container.encode(repairMethod, forKey: .repairMethod)
        try container.encode(repairDate, forKey: .repairDate)
    }
}

struct ReturnProductRecord: Decodable, Identifiable {
    let id: Int
    let customer: Int?
    let service: Int?
    let date: String
    let user: Int?
    let customerName: String?
    let serviceNumber: String?
    let userName: String?
    let productcategoryName: String?
    let productModel: String?

    enum CodingKeys: String, CodingKey {
        case id, customer, service, date, user
        case customerName = "customer_name"
        case serviceNumber = "service_number"
        case userName = "user_name"
        case productcategoryName = "productcategory_name"
        case productModel = "product_model"
    }
}

struct ReturnProductPayload: Encodable {
    let customer: Int
    let service: Int
    let date: String
}

struct ServiceOption: Decodable, Identifiable, Hashable {
    let id: Int
    let serviceNumber: String
    let productcategoryID: Int?
    let productID: Int?
    let productcategoryName: String?
    let productModel: String?

    enum CodingKeys: String, CodingKey {
        case id
        case serviceNumber = "service_number"
        case productcategoryID = "productcategory_id"
        case productID = "product_id"
        case productcategoryName = "productcategory__name"
        case productModel = "product__model"
    }

    var displayLabel: String {
        [serviceNumber, productcategoryName, productModel]
            .compactMap { $0 }
            .filter { !$0.isEmpty }
            .joined(separator: " / ")
    }
}

struct YearValues: Decodable {
    let year: Int
    let values: [Int]
}

struct ServiceCharts: Decodable {
    let chartMonths: [String]
    let chartMonthValues: [Int]
    let chartThreeYears: [YearValues]
    let chartCustomerLabels: [String]
    let chartCustomerValues: [Int]
}

struct ServiceDetailCharts: Decodable {
    let chartMonths: [String]
    let chartMonthValues: [Int]
    let chartThreeYears: [YearValues]
    let chartRepairmanLabels: [String]
    let chartRepairmanValues: [Int]
}

enum DateOnly {
    static let formatter: DateFormatter = {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = TimeZone.current
        formatter.dateFormat = "yyyy-MM-dd"
        return formatter
    }()

    static func string(from date: Date) -> String {
        formatter.string(from: date)
    }

    static func date(from string: String) -> Date? {
        formatter.date(from: string)
    }
}
