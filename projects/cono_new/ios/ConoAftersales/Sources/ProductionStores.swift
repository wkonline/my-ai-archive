import Foundation

@MainActor
final class PlanListStore: ObservableObject {
    @Published var records: [PlanRecord] = []
    @Published var total = 0
    @Published var filters = PlanFilters()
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
            let response = try await APIClient.shared.plans(filters: filters, page: page, pageSize: pageSize)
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

    func loadMoreIfNeeded(current: PlanRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}

@MainActor
final class TaskListStore: ObservableObject {
    @Published var records: [TaskRecord] = []
    @Published var total = 0
    @Published var filters = TaskFilters()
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
            let response = try await APIClient.shared.tasks(filters: filters, page: page, pageSize: pageSize)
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

    func loadMoreIfNeeded(current: TaskRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}

@MainActor
final class DeliveryListStore: ObservableObject {
    @Published var records: [DeliveryRecord] = []
    @Published var total = 0
    @Published var filters = DeliveryFilters()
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
            let response = try await APIClient.shared.deliveries(filters: filters, page: page, pageSize: pageSize)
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

    func loadMoreIfNeeded(current: DeliveryRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}
