import Foundation

struct ProjectProgressStage: Decodable, Identifiable {
    let code: String
    let label: String
    let phase: String
    let status: String
    let done: Bool
    let applicable: Bool
    let date: String?
    let note: String?

    var id: String { code }
}

struct ProjectProgressPhase: Decodable, Identifiable {
    let key: String
    let label: String
    let status: String
    let done: Bool
    let stages: [ProjectProgressStage]

    var id: String { key }
}

struct ProjectProgressRecord: Decodable, Identifiable {
    let id: String
    let projectNumber: String
    let customerName: String
    let productCount: Int
    let progressPercent: Int
    let progressStatus: String
    let progressStatusDisplay: String
    let currentPhaseDisplay: String?
    let deliveryDate: String?
    let isOverdue: Bool
    let daysToDelivery: Int?
    let missingItems: [String]
    let phases: [ProjectProgressPhase]

    enum CodingKeys: String, CodingKey {
        case id
        case projectNumber = "project_number"
        case customerName = "customer_name"
        case productCount = "product_count"
        case progressPercent = "progress_percent"
        case progressStatus = "progress_status"
        case progressStatusDisplay = "progress_status_display"
        case currentPhaseDisplay = "current_phase_display"
        case deliveryDate = "delivery_date"
        case isOverdue = "is_overdue"
        case daysToDelivery = "days_to_delivery"
        case missingItems = "missing_items"
        case phases
    }

    init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = (try? container.decode(String.self, forKey: .id)) ?? ""
        projectNumber = (try? container.decode(String.self, forKey: .projectNumber)) ?? ""
        customerName = (try? container.decode(String.self, forKey: .customerName)) ?? ""
        productCount = (try? container.decodeFlexibleInt(forKey: .productCount)) ?? 0
        progressPercent = (try? container.decodeFlexibleInt(forKey: .progressPercent)) ?? 0
        progressStatus = (try? container.decode(String.self, forKey: .progressStatus)) ?? ""
        progressStatusDisplay = (try? container.decode(String.self, forKey: .progressStatusDisplay)) ?? progressStatus
        currentPhaseDisplay = try? container.decode(String.self, forKey: .currentPhaseDisplay)
        deliveryDate = try? container.decode(String.self, forKey: .deliveryDate)
        isOverdue = (try? container.decode(Bool.self, forKey: .isOverdue)) ?? false
        daysToDelivery = container.decodeFlexibleIntIfPresent(forKey: .daysToDelivery)
        missingItems = (try? container.decode([String].self, forKey: .missingItems)) ?? []
        phases = (try? container.decode([ProjectProgressPhase].self, forKey: .phases)) ?? []
    }
}

struct ProjectProgressResponse: Decodable {
    let count: Int
    let results: [ProjectProgressRecord]
}
