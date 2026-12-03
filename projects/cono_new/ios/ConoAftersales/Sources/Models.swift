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

struct Customer: Codable, Identifiable, Hashable {
    let id: Int
    let companyName: String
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
