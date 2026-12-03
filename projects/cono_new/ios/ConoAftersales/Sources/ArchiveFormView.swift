import SwiftUI

enum ArchiveFormMode {
    case create
    case edit(ArchiveRecord)

    var title: String {
        switch self {
        case .create: return "新增产品档案"
        case .edit: return "编辑产品档案"
        }
    }
}

struct ArchiveFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: ArchiveFormMode
    let onSaved: () -> Void

    @State private var serialNumber: String
    @State private var stockDate: Date
    @State private var categoryID: Int?
    @State private var productID: Int?
    @State private var handlerID: Int?
    @State private var status: Int
    @State private var locationType: Int
    @State private var selectedCustomer: Customer?

    @State private var categories: [ProductCategory] = []
    @State private var allProducts: [Product] = []
    @State private var users: [UserOption] = []

    @State private var showCustomerPicker = false
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: ArchiveFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved
        if case let .edit(record) = mode {
            _serialNumber = State(initialValue: record.serialNumber)
            _stockDate = State(initialValue: DateOnly.date(from: record.stockDate) ?? Date())
            _categoryID = State(initialValue: record.productcategory)
            _productID = State(initialValue: record.product)
            _handlerID = State(initialValue: record.handler)
            _status = State(initialValue: record.status)
            _locationType = State(initialValue: record.locationType)
            _selectedCustomer = State(initialValue: record.customer.map {
                Customer(id: $0, companyName: record.customerName ?? "")
            })
        } else {
            _serialNumber = State(initialValue: "")
            _stockDate = State(initialValue: Date())
            _categoryID = State(initialValue: nil)
            _productID = State(initialValue: nil)
            _handlerID = State(initialValue: nil)
            _status = State(initialValue: 1)
            _locationType = State(initialValue: 1)
            _selectedCustomer = State(initialValue: nil)
        }
    }

    private var editingRecord: ArchiveRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var products: [Product] {
        guard let categoryID else { return allProducts }
        return allProducts.filter { $0.productcategory == categoryID }
    }

    private var needCustomer: Bool {
        status == 2 || status == 4 || locationType == 2
    }

    private var canSave: Bool {
        guard !serialNumber.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              categoryID != nil, productID != nil, handlerID != nil else { return false }
        return !needCustomer || selectedCustomer != nil
    }

    var body: some View {
        NavigationView {
            Form {
                Section("产品信息") {
                    TextField("产品序列号", text: $serialNumber)
                        .autocapitalization(.allCharacters)
                        .disableAutocorrection(true)
                    DatePicker("入库日期", selection: $stockDate, displayedComponents: .date)

                    Picker("产品名称", selection: $categoryID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(categories) { category in
                            Text(category.name).tag(Int?.some(category.id))
                        }
                    }
                    .onChange(of: categoryID) { _ in
                        if !products.contains(where: { $0.id == productID }) {
                            productID = nil
                        }
                    }

                    Picker("产品型号", selection: $productID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(products) { product in
                            Text(product.model).tag(Int?.some(product.id))
                        }
                    }

                    Picker("经手人", selection: $handlerID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(users) { user in
                            Text(user.displayName).tag(Int?.some(user.id))
                        }
                    }
                }

                Section("当前状态") {
                    Picker("当前状态", selection: $status) {
                        Text("公司库存").tag(1)
                        Text("客户试用中").tag(2)
                        Text("维修中").tag(3)
                        Text("客户留用").tag(4)
                    }
                    .onChange(of: status) { value in
                        locationType = (value == 2 || value == 4) ? 2 : 1
                        if value == 1 {
                            selectedCustomer = nil
                        }
                    }

                    Picker("所在位置", selection: $locationType) {
                        Text("公司").tag(1)
                        Text("客户").tag(2)
                    }

                    if needCustomer {
                        Button {
                            showCustomerPicker = true
                        } label: {
                            HStack {
                                Text("当前客户")
                                    .foregroundColor(.primary)
                                Spacer()
                                Text(selectedCustomer?.companyName ?? "请选择")
                                    .foregroundColor(selectedCustomer == nil ? .secondary : .primary)
                                    .lineLimit(1)
                                Image(systemName: "chevron.right")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                }

                Section {
                    Text("寄给客户请走「寄出登记」，返回请走「返回登记」；这里只用于建档和手工纠错。")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }

                if isLoading {
                    Section {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载选项…")
                                .foregroundColor(.secondary)
                        }
                    }
                }
            }
            .navigationTitle(mode.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button {
                        Task { await save() }
                    } label: {
                        if isSaving {
                            ProgressView()
                        } else {
                            Text("保存")
                        }
                    }
                    .disabled(!canSave || isSaving)
                }
            }
            .sheet(isPresented: $showCustomerPicker) {
                CustomerPickerView(selected: $selectedCustomer, source: .business)
            }
            .alert("提示", isPresented: Binding(
                get: { errorMessage != nil },
                set: { if !$0 { errorMessage = nil } }
            )) {
                Button("好", role: .cancel) {}
            } message: {
                Text(errorMessage ?? "")
            }
            .onAppear {
                Task { await loadOptions() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func loadOptions() async {
        guard categories.isEmpty else { return }
        isLoading = true
        do {
            async let categoryRows = APIClient.shared.categories()
            async let productRows = APIClient.shared.allProducts()
            async let userRows = APIClient.shared.users()
            categories = try await categoryRows
            allProducts = try await productRows
            users = try await userRows
            if handlerID == nil {
                handlerID = users.first?.id
            }
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard let categoryID, let productID, let handlerID else { return }
        if needCustomer && selectedCustomer == nil {
            errorMessage = "请选择当前客户"
            return
        }
        isSaving = true
        let payload = ArchivePayload(
            productcategory: categoryID,
            product: productID,
            serialNumber: serialNumber.trimmingCharacters(in: .whitespacesAndNewlines).uppercased(),
            handler: handlerID,
            stockDate: DateOnly.string(from: stockDate),
            status: status,
            locationType: locationType,
            customer: needCustomer ? selectedCustomer?.id : nil
        )
        do {
            if let record = editingRecord {
                _ = try await APIClient.shared.updateProductArchive(id: record.id, payload: payload)
            } else {
                _ = try await APIClient.shared.createProductArchive(payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
