import SwiftUI

enum PlanFormMode {
    case create
    case edit(PlanRecord)

    var title: String {
        switch self {
        case .create: return "新增生产计划"
        case .edit: return "编辑生产计划"
        }
    }
}

private enum PlanSource: String, CaseIterable, Identifiable {
    case contract
    case reserve

    var id: String { rawValue }
    var title: String { self == .contract ? "正式合同" : "备用编号" }
}

struct PlanFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: PlanFormMode
    let onSaved: () -> Void

    @State private var source: PlanSource = .contract
    @State private var selectedContractID: Int?
    @State private var reserveCode = ""
    @State private var selectedCategoryID: Int?
    @State private var selectedProductID: Int?
    @State private var quantity = 1
    @State private var unit = 1
    @State private var configuration = ""
    @State private var effectiveDate = Date()
    @State private var deliveryDate = Date()
    @State private var quantityReason = ""

    @State private var contractOptions: [ContractOption] = []
    @State private var categories: [ProductCategory] = []
    @State private var products: [Product] = []

    @State private var originalQuantity: Int?
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: PlanFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(record) = mode {
            _source = State(initialValue: record.contract == nil ? .reserve : .contract)
            _selectedContractID = State(initialValue: record.contract)
            _reserveCode = State(initialValue: record.reserveCode ?? "")
            _selectedCategoryID = State(initialValue: record.productcategory)
            _selectedProductID = State(initialValue: record.product)
            _quantity = State(initialValue: record.quantity)
            _unit = State(initialValue: record.unit)
            _configuration = State(initialValue: record.configuration ?? "")
            _effectiveDate = State(initialValue: DateOnly.date(from: record.effectiveDate) ?? Date())
            _deliveryDate = State(initialValue: DateOnly.date(from: record.deliveryDate) ?? Date())
            _originalQuantity = State(initialValue: record.quantity)
        }
    }

    private var editingRecord: PlanRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var quantityChanged: Bool {
        guard let originalQuantity else { return false }
        return quantity != originalQuantity
    }

    var body: some View {
        NavigationView {
            Form {
                Section("计划来源") {
                    Picker("来源", selection: $source) {
                        ForEach(PlanSource.allCases) { item in
                            Text(item.title).tag(item)
                        }
                    }
                    .pickerStyle(.segmented)

                    if source == .contract {
                        Picker("合同编号", selection: $selectedContractID) {
                            Text("请选择").tag(Int?.none)
                            ForEach(contractOptions) { contract in
                                Text(contract.contractNumber).tag(Optional(contract.id))
                            }
                        }
                        .disabled(contractOptions.isEmpty)
                    } else {
                        TextField("备用编号", text: $reserveCode)
                            .autocapitalization(.allCharacters)
                            .disableAutocorrection(true)
                            .disabled(editingRecord?.reserveBatch != nil)
                        if editingRecord?.reserveBatch != nil {
                            Text("已有备用编号不可修改")
                                .font(.caption)
                                .foregroundColor(.secondary)
                        }
                    }
                }

                Section("产品") {
                    Picker("产品名称", selection: $selectedCategoryID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(categories) { category in
                            Text(category.name).tag(Optional(category.id))
                        }
                    }
                    .onChange(of: selectedCategoryID) { newValue in
                        selectedProductID = nil
                        if let newValue {
                            Task { await loadProducts(categoryID: newValue) }
                        } else {
                            products = []
                        }
                    }

                    Picker("产品型号", selection: $selectedProductID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(products) { product in
                            Text(product.model).tag(Optional(product.id))
                        }
                    }
                    .disabled(selectedCategoryID == nil || products.isEmpty)

                    HStack {
                        Text("数量")
                        Spacer()
                        TextField("数量", value: $quantity, format: .number)
                            .keyboardType(.numberPad)
                            .multilineTextAlignment(.trailing)
                            .frame(width: 90)
                    }

                    Picker("单位", selection: $unit) {
                        Text("台").tag(1)
                        Text("套").tag(2)
                        Text("个").tag(3)
                    }
                }

                Section("日期") {
                    DatePicker("生效日期", selection: $effectiveDate, displayedComponents: .date)
                    DatePicker("交货日期", selection: $deliveryDate, in: effectiveDate..., displayedComponents: .date)
                        .onChange(of: effectiveDate) { newValue in
                            if deliveryDate < newValue {
                                deliveryDate = newValue
                            }
                        }
                }

                Section("详细配置") {
                    TextEditor(text: $configuration)
                        .frame(minHeight: 90)
                }

                if quantityChanged {
                    Section("数量变更") {
                        TextField("变更原因（必填）", text: $quantityReason)
                    }
                }

                if let record = editingRecord {
                    Section("当前状态") {
                        InfoRow(title: "生产状态", value: record.statusText)
                        InfoRow(title: "已派单", value: "\(record.taskedQuantity ?? 0)")
                        InfoRow(title: "已发货", value: "\(record.deliveredQuantity ?? 0)")
                    }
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

    private var canSave: Bool {
        let hasProject = source == .contract
            ? selectedContractID != nil
            : !reserveCode.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        return hasProject &&
            selectedCategoryID != nil &&
            selectedProductID != nil &&
            quantity > 0 &&
            (!quantityChanged || !quantityReason.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
    }

    private func loadOptions() async {
        isLoading = true
        do {
            async let contractsTask = APIClient.shared.contracts()
            async let categoriesTask = APIClient.shared.categories()
            let (contractList, categoryList) = try await (contractsTask, categoriesTask)
            contractOptions = contractList
            categories = categoryList

            if let record = editingRecord, let contractID = record.contract,
               !contractOptions.contains(where: { $0.id == contractID }) {
                contractOptions.insert(ContractOption(
                    id: contractID,
                    contractNumber: record.planNumber ?? "合同 \(contractID)",
                    customer: nil,
                    customerName: record.customerName
                ), at: 0)
            }

            if let categoryID = selectedCategoryID {
                await loadProducts(categoryID: categoryID)
                if let productID = selectedProductID,
                   !products.contains(where: { $0.id == productID }),
                   let record = editingRecord {
                    products.insert(Product(
                        id: productID,
                        model: record.productModel ?? "",
                        unit: nil,
                        productcategory: record.productcategory,
                        categoryName: record.productcategoryName
                    ), at: 0)
                }
            }
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func loadProducts(categoryID: Int) async {
        do {
            products = try await APIClient.shared.products(categoryID: categoryID)
        } catch {
            products = []
            errorMessage = error.localizedDescription
        }
    }

    private func save() async {
        guard let categoryID = selectedCategoryID, let productID = selectedProductID else {
            errorMessage = "请选择产品名称和型号。"
            return
        }
        if quantityChanged && quantityReason.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            errorMessage = "修改计划数量必须填写变更原因。"
            return
        }

        let payload = PlanPayload(
            contract: source == .contract ? selectedContractID : nil,
            reserveBatch: source == .reserve ? editingRecord?.reserveBatch : nil,
            reserveCodeInput: source == .reserve && editingRecord?.reserveBatch == nil
                ? reserveCode.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
                : nil,
            productcategory: categoryID,
            product: productID,
            quantity: quantity,
            unit: unit,
            configuration: configuration,
            effectiveDate: DateOnly.string(from: effectiveDate),
            deliveryDate: DateOnly.string(from: deliveryDate),
            quantityReason: quantityChanged
                ? quantityReason.trimmingCharacters(in: .whitespacesAndNewlines)
                : nil
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createPlan(payload)
            case let .edit(record):
                _ = try await APIClient.shared.updatePlan(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
