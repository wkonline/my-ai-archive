import Foundation

extension KeyedDecodingContainer {
    func decodeFlexibleDouble(forKey key: Key) throws -> Double {
        if let value = try? decode(Double.self, forKey: key) {
            return value
        }
        if let value = try? decode(String.self, forKey: key) {
            return Double(value) ?? 0
        }
        if let value = try? decode(Int.self, forKey: key) {
            return Double(value)
        }
        throw DecodingError.typeMismatch(
            Double.self,
            DecodingError.Context(
                codingPath: codingPath + [key],
                debugDescription: "Expected a number or numeric string"
            )
        )
    }

    func decodeFlexibleDoubleIfPresent(forKey key: Key) -> Double? {
        guard contains(key), (try? decodeNil(forKey: key)) == false else { return nil }
        return try? decodeFlexibleDouble(forKey: key)
    }

    func decodeFlexibleInt(forKey key: Key) throws -> Int {
        if let value = try? decode(Int.self, forKey: key) {
            return value
        }
        if let value = try? decode(String.self, forKey: key), let intValue = Int(value) {
            return intValue
        }
        if let value = try? decode(Double.self, forKey: key) {
            return Int(value)
        }
        throw DecodingError.typeMismatch(
            Int.self,
            DecodingError.Context(
                codingPath: codingPath + [key],
                debugDescription: "Expected an integer or numeric string"
            )
        )
    }

    func decodeFlexibleIntIfPresent(forKey key: Key) -> Int? {
        guard contains(key), (try? decodeNil(forKey: key)) == false else { return nil }
        return try? decodeFlexibleInt(forKey: key)
    }
}

struct ContractRecord: Decodable, Identifiable {
    let id: Int
    let orderNumber: Int
    let date: String
    let customer: Int
    let customerName: String?
    let contractNumber: String
    let quantity: Int
    let totalPrice: Double
    let paymentCompleted: Bool
    let invoiceCompleted: Bool
    let attachment: String?
    let remark: String?
    let salerName: String?
    let totalCollection: Double?
    let totalInvoice: Double?
    let paymentRatio: Int?
    let invoiceRatio: Int?
    let outstandingBalance: Double?

    enum CodingKeys: String, CodingKey {
        case id
        case orderNumber = "order_number"
        case date
        case customer
        case customerName = "customer_name"
        case contractNumber = "contract_number"
        case quantity
        case totalPrice = "total_price"
        case paymentCompleted = "payment_completed"
        case invoiceCompleted = "invoice_completed"
        case attachment
        case remark
        case salerName = "saler_name"
        case totalCollection = "total_collection"
        case totalInvoice = "total_invoice"
        case paymentRatio = "payment_ratio"
        case invoiceRatio = "invoice_ratio"
        case outstandingBalance = "outstanding_balance"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        orderNumber = (try? container.decode(Int.self, forKey: .orderNumber)) ?? 0
        date = (try? container.decode(String.self, forKey: .date)) ?? ""
        customer = (try? container.decode(Int.self, forKey: .customer)) ?? 0
        customerName = try? container.decode(String.self, forKey: .customerName)
        contractNumber = (try? container.decode(String.self, forKey: .contractNumber)) ?? ""
        quantity = (try? container.decode(Int.self, forKey: .quantity)) ?? 0
        totalPrice = try container.decodeFlexibleDouble(forKey: .totalPrice)
        paymentCompleted = (try? container.decode(Bool.self, forKey: .paymentCompleted)) ?? false
        invoiceCompleted = (try? container.decode(Bool.self, forKey: .invoiceCompleted)) ?? false
        attachment = try? container.decode(String.self, forKey: .attachment)
        remark = try? container.decode(String.self, forKey: .remark)
        salerName = try? container.decode(String.self, forKey: .salerName)
        totalCollection = container.decodeFlexibleDoubleIfPresent(forKey: .totalCollection)
        totalInvoice = container.decodeFlexibleDoubleIfPresent(forKey: .totalInvoice)
        paymentRatio = try? container.decode(Int.self, forKey: .paymentRatio)
        invoiceRatio = try? container.decode(Int.self, forKey: .invoiceRatio)
        outstandingBalance = container.decodeFlexibleDoubleIfPresent(forKey: .outstandingBalance)
    }

    var paymentProgress: Double {
        min(max(Double(paymentRatio ?? 0) / 100, 0), 1)
    }

    var invoiceProgress: Double {
        min(max(Double(invoiceRatio ?? 0) / 100, 0), 1)
    }
}

struct ContractProductRecord: Decodable, Identifiable {
    let id: Int
    let contract: Int
    let category: Int
    let product: Int
    let contractType: String
    let quantity: Int
    let price: Double
    let totalPrice: Double
    let description: String?
    let categoryName: String?
    let productModel: String?
    let unit: String?
    let contractTypeDisplay: String?

    enum CodingKeys: String, CodingKey {
        case id
        case contract
        case category
        case product
        case contractType = "contract_type"
        case quantity
        case price
        case totalPrice = "total_price"
        case description
        case categoryName = "category_name"
        case productModel = "product_model"
        case unit
        case contractTypeDisplay = "contract_type_display"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        contract = (try? container.decode(Int.self, forKey: .contract)) ?? 0
        category = (try? container.decode(Int.self, forKey: .category)) ?? 0
        product = (try? container.decode(Int.self, forKey: .product)) ?? 0
        contractType = (try? container.decode(String.self, forKey: .contractType)) ?? "sale"
        quantity = (try? container.decode(Int.self, forKey: .quantity)) ?? 0
        price = try container.decodeFlexibleDouble(forKey: .price)
        totalPrice = try container.decodeFlexibleDouble(forKey: .totalPrice)
        description = try? container.decode(String.self, forKey: .description)
        categoryName = try? container.decode(String.self, forKey: .categoryName)
        productModel = try? container.decode(String.self, forKey: .productModel)
        unit = try? container.decode(String.self, forKey: .unit)
        contractTypeDisplay = try? container.decode(String.self, forKey: .contractTypeDisplay)
    }
}

struct ContractProductPayload: Encodable {
    let category: Int
    let product: Int
    let contractType: String
    let quantity: Int
    let price: Double
    let description: String

    enum CodingKeys: String, CodingKey {
        case category
        case product
        case contractType = "contract_type"
        case quantity
        case price
        case description
    }
}

struct ContractPayload: Encodable {
    let date: String
    let customer: Int
    let contractNumber: String
    let remark: String
    let attachment: String
    let products: [ContractProductPayload]

    enum CodingKeys: String, CodingKey {
        case date
        case customer
        case contractNumber = "contract_number"
        case remark
        case attachment
        case products
    }
}

enum ContractStatusFilter: String, CaseIterable, Identifiable {
    case all = ""
    case invoicedDebt = "invoiced_debt"
    case uninvoiced = "uninvoiced"

    var id: String { rawValue }

    var title: String {
        switch self {
        case .all: return "全部"
        case .invoicedDebt: return "已开票欠款"
        case .uninvoiced: return "未开票合同"
        }
    }
}

struct ContractFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var keyword = ""
    var status: ContractStatusFilter = .all

    var isActive: Bool {
        startDate != nil || endDate != nil || !keyword.isEmpty || status != .all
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
        if status != .all {
            items.append(URLQueryItem(name: "status", value: status.rawValue))
        }
        return items
    }
}

struct ContractStats: Decodable {
    let count: Int
    let totalAmount: Double
    let pendingCount: Int
    let doneCount: Int

    enum CodingKeys: String, CodingKey {
        case count
        case totalAmount = "total_amount"
        case pendingCount = "pending_count"
        case doneCount = "done_count"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        count = (try? container.decode(Int.self, forKey: .count)) ?? 0
        totalAmount = (try? container.decodeFlexibleDouble(forKey: .totalAmount)) ?? 0
        pendingCount = (try? container.decode(Int.self, forKey: .pendingCount)) ?? 0
        doneCount = (try? container.decode(Int.self, forKey: .doneCount)) ?? 0
    }
}

struct CollectionRecord: Decodable, Identifiable {
    let id: Int
    let customer: Int
    let customerName: String?
    let contract: Int
    let contractNumber: String?
    let date: String
    let amount: Double
    let collectionMethod: Int
    let collectionMethodDisplay: String?
    let salerName: String?
    let contractTotalPrice: Double?
    let contractBalance: Double?
    let collectionRatio: Int?

    enum CodingKeys: String, CodingKey {
        case id
        case customer
        case customerName = "customer_name"
        case contract
        case contractNumber = "contract_number"
        case date
        case amount
        case collectionMethod = "collection_method"
        case collectionMethodDisplay = "collection_method_display"
        case salerName = "saler_name"
        case contractTotalPrice = "contract_total_price"
        case contractBalance = "contract_balance"
        case collectionRatio = "collection_ratio"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        customer = (try? container.decode(Int.self, forKey: .customer)) ?? 0
        customerName = try? container.decode(String.self, forKey: .customerName)
        contract = (try? container.decode(Int.self, forKey: .contract)) ?? 0
        contractNumber = try? container.decode(String.self, forKey: .contractNumber)
        date = (try? container.decode(String.self, forKey: .date)) ?? ""
        amount = try container.decodeFlexibleDouble(forKey: .amount)
        collectionMethod = (try? container.decode(Int.self, forKey: .collectionMethod)) ?? 1
        collectionMethodDisplay = try? container.decode(String.self, forKey: .collectionMethodDisplay)
        salerName = try? container.decode(String.self, forKey: .salerName)
        contractTotalPrice = container.decodeFlexibleDoubleIfPresent(forKey: .contractTotalPrice)
        contractBalance = container.decodeFlexibleDoubleIfPresent(forKey: .contractBalance)
        collectionRatio = try? container.decode(Int.self, forKey: .collectionRatio)
    }
}

struct CollectionContractOption: Decodable, Identifiable {
    let id: Int
    let contractNumber: String
    let balance: Double

    enum CodingKeys: String, CodingKey {
        case id
        case contractNumber = "contract_number"
        case balance
    }

    init(id: Int, contractNumber: String, balance: Double) {
        self.id = id
        self.contractNumber = contractNumber
        self.balance = balance
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        contractNumber = (try? container.decode(String.self, forKey: .contractNumber)) ?? ""
        balance = (try? container.decodeFlexibleDouble(forKey: .balance)) ?? 0
    }
}

struct CollectionPayload: Encodable {
    let customer: Int
    let contract: Int
    let date: String
    let amount: Double
    let collectionMethod: Int

    enum CodingKeys: String, CodingKey {
        case customer
        case contract
        case date
        case amount
        case collectionMethod = "collection_method"
    }
}

struct CollectionFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var keyword = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !keyword.isEmpty
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate {
            items.append(URLQueryItem(name: "date_from", value: DateOnly.string(from: startDate)))
        }
        if let endDate {
            items.append(URLQueryItem(name: "date_to", value: DateOnly.string(from: endDate)))
        }
        if !keyword.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: keyword))
        }
        return items
    }
}

enum CollectionMethod {
    static let options: [(id: Int, title: String)] = [
        (1, "电汇"), (2, "银承"), (3, "现金"), (4, "万纳信"), (5, "迪链")
    ]

    static func title(for value: Int) -> String {
        options.first(where: { $0.id == value })?.title ?? "电汇"
    }
}

struct InvoiceRecord: Decodable, Identifiable {
    let id: Int
    let customer: Int
    let customerName: String?
    let contract: Int
    let contractNumber: String?
    let date: String
    let invoiceNumber: String
    let amount: Double
    let invoiceMan: Int?
    let invoiceManName: String?
    let contractTotalPrice: Double?
    let contractInvoiceRatio: Int?
    let contractBalance: Double?
    let contractUninvoicedAmount: Double?

    enum CodingKeys: String, CodingKey {
        case id
        case customer
        case customerName = "customer_name"
        case contract
        case contractNumber = "contract_number"
        case date
        case invoiceNumber = "invoice_number"
        case amount
        case invoiceMan = "invoice_man"
        case invoiceManName = "invoice_man_name"
        case contractTotalPrice = "contract_total_price"
        case contractInvoiceRatio = "contract_invoice_ratio"
        case contractBalance = "contract_balance"
        case contractUninvoicedAmount = "contract_uninvoiced_amount"
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(Int.self, forKey: .id)
        customer = (try? container.decode(Int.self, forKey: .customer)) ?? 0
        customerName = try? container.decode(String.self, forKey: .customerName)
        contract = (try? container.decode(Int.self, forKey: .contract)) ?? 0
        contractNumber = try? container.decode(String.self, forKey: .contractNumber)
        date = (try? container.decode(String.self, forKey: .date)) ?? ""
        invoiceNumber = (try? container.decode(String.self, forKey: .invoiceNumber)) ?? ""
        amount = try container.decodeFlexibleDouble(forKey: .amount)
        invoiceMan = try? container.decode(Int.self, forKey: .invoiceMan)
        invoiceManName = try? container.decode(String.self, forKey: .invoiceManName)
        contractTotalPrice = container.decodeFlexibleDoubleIfPresent(forKey: .contractTotalPrice)
        contractInvoiceRatio = try? container.decode(Int.self, forKey: .contractInvoiceRatio)
        contractBalance = container.decodeFlexibleDoubleIfPresent(forKey: .contractBalance)
        contractUninvoicedAmount = container.decodeFlexibleDoubleIfPresent(forKey: .contractUninvoicedAmount)
    }
}

struct InvoiceContractOption: Decodable, Identifiable {
    let id: Int
    let contractNumber: String

    enum CodingKeys: String, CodingKey {
        case id
        case contractNumber = "contract_number"
    }

    init(id: Int, contractNumber: String) {
        self.id = id
        self.contractNumber = contractNumber
    }
}

struct InvoicePayload: Encodable {
    let customer: Int
    let contract: Int
    let date: String
    let amount: Double
    let invoiceNumber: String

    enum CodingKeys: String, CodingKey {
        case customer
        case contract
        case date
        case amount
        case invoiceNumber = "invoice_number"
    }
}

struct InvoiceFilters: Equatable {
    var startDate: Date?
    var endDate: Date?
    var keyword = ""

    var isActive: Bool {
        startDate != nil || endDate != nil || !keyword.isEmpty
    }

    var queryItems: [URLQueryItem] {
        var items: [URLQueryItem] = []
        if let startDate {
            items.append(URLQueryItem(name: "date_from", value: DateOnly.string(from: startDate)))
        }
        if let endDate {
            items.append(URLQueryItem(name: "date_to", value: DateOnly.string(from: endDate)))
        }
        if !keyword.isEmpty {
            items.append(URLQueryItem(name: "keyword", value: keyword))
        }
        return items
    }
}

struct ContractCharts: Decodable {
    let year: Int?
    let salesman: [ChartPoint]?
}

struct ChartPoint: Decodable {
    let name: String
    let value: Double
}

struct HomeDashboard: Decodable {
    let charts: HomeCharts
    let metrics: HomeMetrics?
    let year: Int?
}

struct HomeCharts: Decodable {
    let yearLabels: [String]
    let yearValues: [Double]
    let pieLabels: [String]
    let pieValues: [Double]
    let salerPieLabels: [String]?
    let salerPieValues: [Double]?

    enum CodingKeys: String, CodingKey {
        case yearLabels = "year_labels"
        case yearValues = "year_values"
        case pieLabels = "pie_labels"
        case pieValues = "pie_values"
        case salerPieLabels = "saler_pie_labels"
        case salerPieValues = "saler_pie_values"
    }
}

struct HomeMetrics: Decodable {
    let yearContractAmount: Double
    let yearContractCount: Int
    let quarterCollectionAmount: Double
    let monthDeliveryQty: Int
    let customerCount: Int

    enum CodingKeys: String, CodingKey {
        case yearContractAmount = "year_contract_amount"
        case yearContractCount = "year_contract_count"
        case quarterCollectionAmount = "quarter_collection_amount"
        case monthDeliveryQty = "month_delivery_qty"
        case customerCount = "customer_count"
    }
}

enum Money {
    static func string(_ value: Double, decimals: Bool = false) -> String {
        let formatter = NumberFormatter()
        formatter.numberStyle = .decimal
        formatter.minimumFractionDigits = decimals ? 2 : 0
        formatter.maximumFractionDigits = decimals ? 2 : 0
        return formatter.string(from: NSNumber(value: value)) ?? String(format: "%.2f", value)
    }

    static func compact(_ value: Double) -> String {
        if abs(value) >= 10000 {
            return String(format: "%.1f万", value / 10000)
        }
        return string(value)
    }
}
