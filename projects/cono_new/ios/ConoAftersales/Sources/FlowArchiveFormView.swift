import SwiftUI

struct FlowArchiveFormView: View {
    enum Mode {
        case create, edit(ProductArchiveRecord)
    }
    let mode: Mode
    let onSaved: () async -> Void

    @Environment(\.dismiss) private var dismiss
    @StateObject private var customers = CustomerPickerSource.business()
    @StateObject private var categories = ProductCategoryStore()
    @StateObject private var products = ProductStore()

    @State private var productcategory = 0
    @State private var product = 0
    @State private var serialNumber = ""
    @State private var handler = 0
    @State private var stockDate: Date
    @State private var status = ArchiveStatusFilter.inStock

    @State private var errorMessage: String?

    init(mode: Mode, onSaved: @escaping () async -> Void) {
        self.mode = mode
        self.onSaved = onSaved
        _stockDate = State(initialValue: mode == .edit ? (DateOnly.date(from: mode.editInstance.stockDate) ?? Date()) : Date())
    }

    var isEditing: Bool { mode == .edit }
    var editTarget: ProductArchiveRecord? { mode == .edit ? mode.editInstance : nil }

    var body: some View {
        NavigationView {
            Form {
                Section("产品信息") {
                    Picker("产品名称", selection: $productcategory) {
                        Text("请选择").tag(0)
                        ForEach(categories.items) { cat in
                            Text(cat.name).tag(cat.id as Int)
                        }
                    }
                    .onChange(of: productcategory) { _ in loadProducts() }

                    if productcategory != 0 {
                        Picker("产品型号", selection: $product) {
                            Text("请选择").tag(0)
                            ForEach(products.items) { p in
                                Text(p.model).tag(p.id as Int)
                            }
                        }
                    }

                    TextField("序列号", text: $serialNumber)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                        .textInputAutocapitalization(.never)
                }

                Section("经手与日期") {
                    Text(auth.currentUser.map { "经手人：\($0.username)" } ?? "")
                        .foregroundColor(.secondary)
                    DatePicker("入库日期", selection: $stockDate, displayedComponents: .date)
                }

                Section("状态") {
                    Picker("当前状态", selection: $status) {
                        ForEach(ArchiveStatusFilter.allCases) { f in
                            Text(f.title).tag(f)
                        }
                    }
                    if [2, 4].contains(status.rawValue) {
                        Picker("客户", selection: $customers.selectedID) {
                            Text("请选择").tag(nil as Int?)
                            ForEach(customers.items) { c in
                                Text(c.companyName).tag(c.id as Int?)
                            }
                        }
                    }
                }
            }
            .navigationTitle(isEditing ? "编辑档案" : "新建档案")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) { Button("保存") { save() } }
            }
            .alert("错误", isPresented: .constant(errorMessage != nil)) {
                Button("好", role: .cancel) { errorMessage = nil }
            } message: { Text(errorMessage ?? "") }
            .onAppear { setupForm() }
        }
        .navigationViewStyle(.stack)
    }

    private func setupForm() {
        Task {
            await categories.load()
            if let target = editTarget {
                productcategory = target.productcategory
                await products.load(categoryID: target.productcategory)
                product = target.product
                serialNumber = target.serialNumber
                handler = target.handler
                stockDate = DateOnly.date(from: target.stockDate) ?? Date()
                status = ArchiveStatusFilter(rawValue: target.status) ?? .inStock
            } else {
                handler = auth.currentUser?.id ?? 0
                status = .inStock
            }
        }
    }

    private func loadProducts() {
        Task { await products.load(categoryID: productcategory) }
    }

    private func save() async {
        guard productcategory != 0 else { errorMessage = "请选择产品名称"; return }
        guard product != 0 else { errorMessage = "请选择产品型号"; return }
        guard !serialNumber.trimmingCharacters(in: .whitespaces).isEmpty else { errorMessage = "请输入序列号"; return }
        if [2, 4].contains(status.rawValue), customers.selectedID == nil {
            errorMessage = "该状态需要选择客户"
            return
        }

        errorMessage = nil
        do {
            if let target = editTarget {
                let payload = ProductArchivePayload(
                    productcategory: productcategory,
                    product: product,
                    serialNumber: serialNumber.trimmingCharacters(in: .whitespaces),
                    handler: handler,
                    stockDate: DateOnly.string(from: stockDate),
                    status: status.rawValue,
                    customer: customers.selectedID
                )
                try await APIClient.shared.updateProductArchive(id: target.id, payload: payload)
            } else {
                let payload = ProductArchivePayload(
                    productcategory: productcategory,
                    product: product,
                    serialNumber: serialNumber.trimmingCharacters(in: .whitespaces),
                    handler: handler,
                    stockDate: DateOnly.string(from: stockDate),
                    status: status.rawValue,
                    customer: customers.selectedID
                )
                try await APIClient.shared.createProductArchive(payload: payload)
            }
            await onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}

// MARK: - Helpers

private extension FlowArchiveFormView.Mode {
    var editInstance: ProductArchiveRecord {
        guard case .edit(let r) = self else { fatalError() }
        return r
    }
}

private class CustomerPickerSource: ObservableObject {
    @Published var items: [Customer] = []
    @Published var selectedID: Int?

    static func business() -> CustomerPickerSource {
        let src = CustomerPickerSource()
        Task { src.load(keyword: "") }
        return src
    }

    func load(keyword: String) async {
        do { items = try await APIClient.shared.customerOptions(query: keyword, pageSize: 200) } catch {}
    }
}

private class ProductCategoryStore: ObservableObject {
    @Published var items: [ProductCategory] = []
    func load() async {
        do { items = try await APIClient.shared.categories() } catch {}
    }
}

private class ProductStore: ObservableObject {
    @Published var items: [Product] = []
    func load(categoryID: Int) async {
        guard categoryID != 0 else { items = []; return }
        do { items = try await APIClient.shared.products(categoryID: categoryID) } catch {}
    }
}


