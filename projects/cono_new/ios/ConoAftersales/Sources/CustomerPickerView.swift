import SwiftUI

enum CustomerPickerSource {
    case all
    case serviceDetail
    case returnProduct
    case delivery
    case collection
    case invoice
    case business

    var title: String {
        switch self {
        case .all: return "选择客户"
        case .serviceDetail: return "选择待维修客户"
        case .returnProduct: return "选择待返件客户"
        case .delivery: return "选择发货客户"
        case .collection: return "选择回款客户"
        case .invoice: return "选择开票客户"
        case .business: return "选择客户"
        }
    }

    func search(_ query: String) async throws -> [Customer] {
        switch self {
        case .all:
            return try await APIClient.shared.customers(query: query)
        case .serviceDetail:
            return try await APIClient.shared.serviceDetailCustomers(query: query)
        case .returnProduct:
            return try await APIClient.shared.returnProductCustomers(query: query)
        case .delivery:
            return try await APIClient.shared.customerOptions(query: query)
        case .collection:
            return try await APIClient.shared.collectionCustomers(query: query)
        case .invoice:
            return try await APIClient.shared.invoiceCustomers(query: query)
        case .business:
            return try await APIClient.shared.customerOptions(query: query)
        }
    }
}

struct CustomerPickerView: View {
    @Environment(\.dismiss) private var dismiss
    @Binding var selected: Customer?

    let source: CustomerPickerSource

    @State private var query = ""
    @State private var customers: [Customer] = []
    @State private var isLoading = false
    @State private var errorMessage: String?
    @State private var searchTask: Task<Void, Never>?

    init(selected: Binding<Customer?>, source: CustomerPickerSource = .all) {
        _selected = selected
        self.source = source
    }

    var body: some View {
        NavigationView {
            List {
                if isLoading && customers.isEmpty {
                    HStack {
                        Spacer()
                        ProgressView("搜索中…")
                        Spacer()
                    }
                    .padding(.vertical, 30)
                } else if customers.isEmpty {
                    Text(errorMessage ?? "没有找到客户")
                        .foregroundColor(.secondary)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 40)
                } else {
                    ForEach(customers) { customer in
                        Button {
                            selected = customer
                            dismiss()
                        } label: {
                            HStack {
                                Text(customer.companyName)
                                    .foregroundColor(.primary)
                                Spacer()
                                if selected?.id == customer.id {
                                    Image(systemName: "checkmark")
                                        .foregroundColor(.blue)
                                }
                            }
                        }
                    }
                }
            }
            .listStyle(.plain)
            .searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: "搜索客户名称")
            .onChange(of: query) { _ in
                searchTask?.cancel()
                searchTask = Task {
                    try? await Task.sleep(nanoseconds: 300_000_000)
                    if !Task.isCancelled {
                        await search()
                    }
                }
            }
            .navigationTitle(source.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
            }
            .onAppear {
                Task { await search() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func search() async {
        guard !isLoading else { return }
        isLoading = true
        do {
            customers = try await source.search(query)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}
