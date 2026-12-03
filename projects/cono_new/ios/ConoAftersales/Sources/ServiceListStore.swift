import Foundation

@MainActor
final class ServiceListStore: ObservableObject {
    @Published var services: [Service] = []
    @Published var total: Int = 0
    @Published var filters = ServiceFilters()
    @Published var isLoading = false
    @Published var errorMessage: String?

    private var page = 1
    private let pageSize = 20

    var hasMore: Bool {
        services.count < total
    }

    func load(reset: Bool = true) async {
        guard !isLoading else { return }
        isLoading = true
        if reset {
            page = 1
        }
        do {
            let response = try await APIClient.shared.services(
                filters: filters,
                page: page,
                pageSize: pageSize
            )
            if reset {
                services = response.results
            } else {
                services.append(contentsOf: response.results)
            }
            total = response.count
            page += 1
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    func loadMoreIfNeeded(current: Service) async {
        guard current.id == services.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}
