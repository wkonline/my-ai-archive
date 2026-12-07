import Foundation

@MainActor
final class AdminListStore: ObservableObject {
    let module: AdminModule

    @Published var records: [AdminRecord] = []
    @Published var total = 0
    @Published var isLoading = false
    @Published var errorMessage: String?
    @Published var keyword = ""

    private let pageSize = 30
    private var page = 1
    private var hasLoaded = false

    init(module: AdminModule) {
        self.module = module
    }

    func loadIfNeeded() async {
        guard !hasLoaded else { return }
        hasLoaded = true
        await load(reset: true)
    }

    func search() async {
        page = 1
        await load(reset: true)
    }

    func loadMore() async {
        guard !isLoading, records.count < total else { return }
        page += 1
        await load(reset: false)
    }

    func load(reset: Bool) async {
        guard !isLoading else { return }
        if reset {
            page = 1
        }
        isLoading = true
        errorMessage = nil

        var query = [
            URLQueryItem(name: "page", value: String(page)),
            URLQueryItem(name: "page_size", value: String(pageSize))
        ]
        if let searchKey = module.searchKey {
            let text = keyword.trimmingCharacters(in: .whitespacesAndNewlines)
            if !text.isEmpty {
                query.append(URLQueryItem(name: searchKey, value: text))
            }
        }

        do {
            let json = try await APIClient.shared.adminJSON(path: endpoint, query: query)
            let pageData = Self.parse(json, offset: (page - 1) * pageSize)
            if reset {
                records = pageData.records
            } else {
                records.append(contentsOf: pageData.records)
            }
            total = pageData.total
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private var endpoint: String {
        if let endpoint = module.endpoint { return endpoint }
        switch module {
        case .company: return "company/"
        case .systemSetting: return "system-setting/"
        case .backup: return "backup/list/"
        default: return ""
        }
    }

    private static func parse(_ json: Any, offset: Int) -> (records: [AdminRecord], total: Int) {
        if let list = json as? [[String: Any]] {
            return (list.enumerated().map { AdminRecord(values: $0.element, fallback: offset + $0.offset) }, list.count)
        }
        if let dict = json as? [String: Any] {
            if let results = dict["results"] as? [[String: Any]] {
                let total = dict["count"] as? Int ?? results.count
                return (results.enumerated().map { AdminRecord(values: $0.element, fallback: offset + $0.offset) }, total)
            }
            if !dict.isEmpty {
                return ([AdminRecord(values: dict, fallback: offset)], 1)
            }
        }
        return ([], 0)
    }
}
