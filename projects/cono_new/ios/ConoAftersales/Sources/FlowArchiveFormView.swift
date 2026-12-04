import SwiftUI

struct FlowArchiveFormView: View {
    enum Mode {
        case create, edit(ProductArchiveRecord)
    }
    let mode: Mode
    let onSaved: () async -> Void
    @Environment(\.dismiss) private var dismiss
    @EnvironmentObject private var auth: AuthStore

    @State private var categories: [ProductCategory] = []
    @State private var products: [Product] = []
    @State private var productcategory = 0
    @State private var product = 0
    @State private var serialNumber = ""
    @State private var handler = 0
    @State private var stockDate: Date
    @State private var status = ArchiveStatusFilter.inStock
    @State private var selectedCustomer: Customer?
    @State private var showCustomerPicker = false
    @State private var errorMessage: String?

    init(mode: Mode, onSaved: @escaping () async -> Void) {
        self.mode = mode
        self.onSaved = onSaved
        switch mode {
        case .create:
            _stockDate = State(initialValue: Date())
        case .edit(let record):
            _stockDate = State(initialValue: DateOnly.date(from: record.stockDate) ?? Date())
        }
    }

    var isEditing: Bool {
        if case .edit = mode { return true }
        return false
    }

    var editTarget: ProductArchiveRecord? {
        if case .edit(let record) = mode { return record }
        return nil
    }

    var body: some View {
        NavigationView {
            Form {
                Section("产品信息") {
                    Picker("产品名称", selection: $productcategory) {
                        Text("请选择").tag(0)
                        ForEach(categories) { cat in
                            Text(cat.name).tag(cat.id as Int)
                        }
                    }
                    .onChange(of: productcategory) { _ in
                        Task { await loadProducts() }
                    }

                    if productcategory != 0 {
                        Picker("产品型号", selection: $product) {
                            Text("请选择").tag(0)
                            ForEach(products) { p in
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
                    HStack {
                        Text("经手人")
                            .foregroundColor(.secondary)
                        Spacer()
                        Text(auth.user?.username ?? "-")
                    }
                    DatePicker("入库日期", selection: $stockDate, displayedComponents: .date)
                }

                Section("状态") {
                    Picker("当前状态", selection: $status) {
                        ForEach(ArchiveStatusFilter.allCases.filter { $0 != .all }) { f in
                            Text(f.title).tag(f)
                        }
                    }
                    if [2, 4].contains(status.rawValue) {
                        Button("选择客户") { showCustomerPicker = true }
                            .foregroundColor(.primary)
                    }
                }
            }
            .navigationTitle(isEditing ? "编辑档案" : "新建档案")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("取消") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("保存") {
                        Task { await save() }
                    }
                }
            }
            .alert("错误", isPresented: .constant(errorMessage != nil)) {
                Button("好", role: .cancel) { errorMessage = nil }
            } message: { Text(errorMessage ?? "") }
            .sheet(isPresented: $showCustomerPicker) {
                CustomerPickerView(selected: Binding(
                    get: { selectedCustomer },
                    set: { selectedCustomer = $0 }
                ), source: .business)
            }
            .onAppear { setupForm() }
        }
        .navigationViewStyle(.stack)
    }

    private func setupForm() {
        Task {
            do {
                categories = try await APIClient.shared.categories()
            } catch {}
            if let target = editTarget {
                productcategory = target.productcategory
                do {
                    products = try await APIClient.shared.products(categoryID: target.productcategory)
                } catch {}
                product = target.product
                serialNumber = target.serialNumber
                handler = target.handler
                stockDate = DateOnly.date(from: target.stockDate) ?? Date()
                status = ArchiveStatusFilter(rawValue: target.status) ?? .inStock
                selectedCustomer = target.customer.map { Customer(id: $0, companyName: target.customerName ?? "") }
            } else {
                handler = auth.user?.id ?? 0
                status = .inStock
                selectedCustomer = nil
            }
        }
    }

    private func loadProducts() async {
        guard productcategory != 0 else { products = []; return }
        do { products = try await APIClient.shared.products(categoryID: productcategory) } catch {}
    }

    private func save() async {
        guard productcategory != 0 else { errorMessage = "请选择产品名称"; return }
        guard product != 0 else { errorMessage = "请选择产品型号"; return }
        guard !serialNumber.trimmingCharacters(in: .whitespaces).isEmpty else { errorMessage = "请输入序列号"; return }
        guard handler != 0 else { errorMessage = "无法获取当前登录用户，请重新登录后重试"; return }
        guard status != .all else { errorMessage = "请选择有效的当前状态"; return }
        if [2, 4].contains(status.rawValue), selectedCustomer == nil {
            errorMessage = "该状态需要选择客户"
            return
        }

        errorMessage = nil
        do {
            let payload = ProductArchivePayload(
                productcategory: productcategory,
                product: product,
                serialNumber: serialNumber.trimmingCharacters(in: .whitespaces),
                handler: handler,
                stockDate: DateOnly.string(from: stockDate),
                status: status.rawValue,
                locationType: [2, 4].contains(status.rawValue) ? 2 : 1,
                customer: selectedCustomer?.id
            )
            if let target = editTarget {
                _ = try await APIClient.shared.updateProductArchive(id: target.id, payload: payload)
            } else {
                _ = try await APIClient.shared.createProductArchive(payload: payload)
            }
            await onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
