import Foundation

@MainActor
final class ReturnProductListStore: ObservableObject {
    @Published var records: [ReturnProductRecord] = []
    @Published var total: Int = 0
    @Published var filters = ReturnProductFilters()
    @Published var isLoading = false
    @Published var errorMessage: String?

    private var page = 1
    private let pageSize = 20

    var hasMore: Bool {
        records.count < total
    }

    func load(reset: Bool = true) async {
        guard !isLoading else { return }
        isLoading = true
        if reset {
            page = 1
        }
        do {
            let response = try await APIClient.shared.returnProducts(
                filters: filters,
                page: page,
                pageSize: pageSize
            )
            if reset {
                records = response.results
            } else {
                records.append(contentsOf: response.results)
            }
            total = response.count
            page += 1
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    func loadMoreIfNeeded(current: ReturnProductRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}
