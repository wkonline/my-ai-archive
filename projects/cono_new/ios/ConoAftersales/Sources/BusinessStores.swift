import Foundation

@MainActor
final class ContractListStore: ObservableObject {
    @Published var records: [ContractRecord] = []
    @Published var total = 0
    @Published var stats: ContractStats?
    @Published var filters = ContractFilters()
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
            let response = try await APIClient.shared.contractRecords(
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

    func loadMoreIfNeeded(current: ContractRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }

    func loadStats() async {
        do {
            stats = try await APIClient.shared.contractStats()
        } catch {
            // 统计卡片失败不影响列表
        }
    }
}

@MainActor
final class CollectionListStore: ObservableObject {
    @Published var records: [CollectionRecord] = []
    @Published var total = 0
    @Published var filters = CollectionFilters()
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
            let response = try await APIClient.shared.collections(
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

    func loadMoreIfNeeded(current: CollectionRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}

@MainActor
final class InvoiceListStore: ObservableObject {
    @Published var records: [InvoiceRecord] = []
    @Published var total = 0
    @Published var filters = InvoiceFilters()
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
            let response = try await APIClient.shared.invoices(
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

    func loadMoreIfNeeded(current: InvoiceRecord) async {
        guard current.id == records.last?.id, hasMore, !isLoading else { return }
        await load(reset: false)
    }
}
