import SwiftUI

struct CustomerPickerView: View {
    @Environment(\.dismiss) private var dismiss
    @Binding var selected: Customer?

    @State private var query = ""
    @State private var customers: [Customer] = []
    @State private var isLoading = false
    @State private var errorMessage: String?
    @State private var searchTask: Task<Void, Never>?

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
            .navigationTitle("选择客户")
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
            customers = try await APIClient.shared.customers(query: query)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }
}
