import Foundation

@MainActor
final class FlowOutListStore: ObservableObject {
    @Published var records: [FlowOutRecord] = []
    @Published var total: Int = 0
    @Published var filters = FlowFilters()
    @Published var isLoading = false
    @Published var errorMessage: String?

    private var page = 1
    private let pageSize = 20

    var hasMore: Bool { records.count < total }

    func load(reset: Bool = true) async {
        guard !isLoading else { return }
        isLoading = true
        if reset { page = 1 }
        do {
            let response = try await APIClient.shared.flowOuts(
                filters: filters, page: page, pageSize: pageSize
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

    func loadMoreIfNeeded(current: FlowOutRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}
