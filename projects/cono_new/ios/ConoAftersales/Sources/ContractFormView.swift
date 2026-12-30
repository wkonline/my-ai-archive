import SwiftUI

enum ContractFormMode {
    case create
    case edit(ContractRecord)

    var title: String {
        switch self {
        case .create: return "新增合同"
        case .edit: return "编辑合同"
        }
    }
}

private struct ContractProductDraft: Identifiable {
    let id = UUID()
    var categoryID: Int?
    var productID: Int?
    var contractType = "sale"
    var quantity = 1
    var price = ""
    var description = ""

    var amount: Double {
        Double(quantity) * (Double(price.replacingOccurrences(of: ",", with: ".")) ?? 0)
    }
}

struct ContractFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: ContractFormMode
    let onSaved: () -> Void

    @State private var selectedCustomer: Customer?
    @State private var contractNumber: String
    @State private var date: Date
    @State private var remark: String
    @State private var attachment: String
    @State private var rows: [ContractProductDraft]

    @State private var categories: [ProductCategory] = []
    @State private var products: [Product] = []

    @State private var showCustomerPicker = false
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: ContractFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(record) = mode {
            _selectedCustomer = State(initialValue: Customer(
                id: record.customer,
                companyName: record.customerName ?? ""
            ))
            _contractNumber = State(initialValue: record.contractNumber)
            _date = State(initialValue: DateOnly.date(from: record.date) ?? Date())
            _remark = State(initialValue: record.remark ?? "")
            _attachment = State(initialValue: record.attachment ?? "")
            _rows = State(initialValue: [])
        } else {
            _selectedCustomer = State(initialValue: nil)
            _contractNumber = State(initialValue: ContractFormView.defaultContractNumber())
            _date = State(initialValue: Date())
            _remark = State(initialValue: "")
            _attachment = State(initialValue: "")
            _rows = State(initialValue: [ContractProductDraft()])
        }
    }

    private var editingRecord: ContractRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var totalAmount: Double {
        rows.reduce(0) { $0 + $1.amount }
    }

    private var canSave: Bool {
        guard selectedCustomer != nil,
              !contractNumber.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              totalAmount > 0 else { return false }
        return rows.contains { $0.categoryID != nil && $0.productID != nil && $0.quantity > 0 }
    }

    var body: some View {
        NavigationView {
            Form {
                Section("基础信息") {
                    DatePicker("合同日期", selection: $date, displayedComponents: .date)
                    Button {
                        showCustomerPicker = true
                    } label: {
                        HStack {
                            Text("客户名称")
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
                    TextField("合同编号", text: $contractNumber)
                        .autocapitalization(.allCharacters)
                        .disableAutocorrection(true)
                    TextField("备注（选填）", text: $remark)
                }

                Section {
                    ForEach($rows) { $row in
                        ContractProductDraftRow(
                            row: $row,
                            categories: categories,
                            products: products
                        )
                        .padding(.vertical, 4)
                    }
                    .onDelete { offsets in
                        rows.remove(atOffsets: offsets)
                        if rows.isEmpty {
                            rows.append(ContractProductDraft())
                        }
                    }

                    Button {
                        rows.append(ContractProductDraft())
                    } label: {
                        Label("添加产品明细", systemImage: "plus.circle")
                    }
                } header: {
                    Text("产品明细")
                } footer: {
                    Text("合同金额由产品数量 × 单价自动计算，金额为 0 时不能保存。")
                }

                Section("汇总") {
                    HStack {
                        Text("明细行数")
                        Spacer()
                        Text("\(rows.count)")
                    }
                    HStack {
                        Text("合同金额")
                        Spacer()
                        Text("¥\(Money.string(totalAmount, decimals: true))")
                            .fontWeight(.semibold)
                            .foregroundColor(.blue)
                    }
                }

                if isLoading {
                    Section {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载产品与客户选项…")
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
        isLoading = true
        do {
            async let categoriesTask = APIClient.shared.categories()
            async let productsTask = APIClient.shared.allProducts()
            let (loadedCategories, loadedProducts) = try await (categoriesTask, productsTask)
            categories = loadedCategories
            products = loadedProducts

            if let record = editingRecord {
                let existing = try await APIClient.shared.contractProducts(contractID: record.id)
                rows = existing.map { item in
                    ContractProductDraft(
                        categoryID: item.category,
                        productID: item.product,
                        contractType: item.contractType,
                        quantity: item.quantity,
                        price: String(format: "%.2f", item.price),
                        description: item.description ?? ""
                    )
                }
                if rows.isEmpty {
                    rows = [ContractProductDraft()]
                }
                for item in existing {
                    if !products.contains(where: { $0.id == item.product }) {
                        products.append(Product(
                            id: item.product,
                            model: item.productModel ?? "型号 \(item.product)",
                            unit: item.unit,
                            productcategory: item.category,
                            categoryName: item.categoryName
                        ))
                    }
                }
            }
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard let customer = selectedCustomer else {
            errorMessage = "请选择客户。"
            return
        }
        let validRows = rows.filter {
            $0.categoryID != nil && $0.productID != nil && $0.quantity > 0
        }
        guard !validRows.isEmpty else {
            errorMessage = "请至少添加一条有效的产品明细。"
            return
        }
        let total = validRows.reduce(0) { $0 + $1.amount }
        guard total > 0 else {
            errorMessage = "合同金额不能为 0，请填写产品单价。"
            return
        }

        let payload = ContractPayload(
            date: DateOnly.string(from: date),
            customer: customer.id,
            contractNumber: contractNumber.trimmingCharacters(in: .whitespacesAndNewlines),
            remark: remark,
            attachment: attachment,
            products: validRows.map { row in
                ContractProductPayload(
                    category: row.categoryID!,
                    product: row.productID!,
                    contractType: row.contractType,
                    quantity: row.quantity,
                    price: Double(row.price.replacingOccurrences(of: ",", with: ".")) ?? 0,
                    description: row.description
                )
            }
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createContract(payload)
            case let .edit(record):
                _ = try await APIClient.shared.updateContract(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }

    private static func defaultContractNumber() -> String {
        let calendar = Calendar.current
        let year = calendar.component(.year, from: Date())
        let month = String(format: "%02d", calendar.component(.month, from: Date()))
        let day = String(format: "%02d", calendar.component(.day, from: Date()))
        return "CN\(year)W\(month)\(day)"
    }
}

private struct ContractProductDraftRow: View {
    @Binding var row: ContractProductDraft

    let categories: [ProductCategory]
    let products: [Product]

    @State private var showCategoryPicker = false
    @State private var categorySearch = ""
    @State private var fetchedProducts: [Product] = []
    @State private var isLoadingProducts = false

    private var selectedCategoryName: String? {
        guard let categoryID = row.categoryID else { return nil }
        if let category = categories.first(where: { $0.id == categoryID }) {
            return category.name
        }
        if let product = products.first(where: { $0.productcategory == categoryID }),
           let name = product.categoryName, !name.isEmpty {
            return name
        }
        if let product = fetchedProducts.first, let name = product.categoryName, !name.isEmpty {
            return name
        }
        return nil
    }

    private var availableProducts: [Product] {
        guard let categoryID = row.categoryID else { return [] }
        var seen = Set<Int>()
        return (products.filter { $0.productcategory == categoryID } + fetchedProducts)
            .filter { seen.insert($0.id).inserted }
            .sorted { $0.model.localizedStandardCompare($1.model) == .orderedAscending }
    }

    private var filteredCategories: [ProductCategory] {
        let text = categorySearch.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return categories }
        return categories.filter { $0.name.localizedCaseInsensitiveContains(text) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Button {
                categorySearch = ""
                showCategoryPicker = true
            } label: {
                HStack {
                    Text("产品名称")
                        .foregroundColor(.primary)
                    Spacer()
                    Text(selectedCategoryName ?? "请选择")
                        .foregroundColor(row.categoryID == nil ? .secondary : .primary)
                        .lineLimit(1)
                    Image(systemName: "chevron.right")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            }
            .buttonStyle(.plain)
            .onChange(of: row.categoryID) { _ in
                row.productID = nil
                fetchedProducts = []
            }
            .sheet(isPresented: $showCategoryPicker) {
                NavigationView {
                    List(filteredCategories) { category in
                        Button {
                            row.categoryID = category.id
                            showCategoryPicker = false
                        } label: {
                            HStack {
                                Text(category.name)
                                Spacer()
                                if row.categoryID == category.id {
                                    Image(systemName: "checkmark")
                                        .foregroundColor(.blue)
                                }
                            }
                        }
                        .buttonStyle(.plain)
                    }
                    .searchable(text: $categorySearch, prompt: "搜索产品名称")
                    .navigationTitle("选择产品名称")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button("取消") { showCategoryPicker = false }
                        }
                    }
                    .overlay {
                        if filteredCategories.isEmpty {
                            Text("没有找到产品名称")
                                .foregroundColor(.secondary)
                        }
                    }
                }
                .navigationViewStyle(.stack)
            }
            .task(id: row.categoryID) {
                guard let categoryID = row.categoryID else {
                    fetchedProducts = []
                    return
                }
                isLoadingProducts = true
                defer { isLoadingProducts = false }
                do {
                    let loaded = try await APIClient.shared.products(categoryID: categoryID)
                    if row.categoryID == categoryID {
                        fetchedProducts = loaded
                    }
                } catch {
                    if row.categoryID == categoryID {
                        fetchedProducts = []
                    }
                }
            }

            Picker("产品型号", selection: $row.productID) {
                Text("请选择").tag(Int?.none)
                ForEach(availableProducts) { product in
                    Text(product.model).tag(Optional(product.id))
                }
            }
            .disabled(row.categoryID == nil || (availableProducts.isEmpty && !isLoadingProducts))

            if isLoadingProducts {
                HStack(spacing: 6) {
                    ProgressView()
                    Text("加载产品型号…")
                        .font(.caption)
                        .foregroundColor(.secondary)
                }
            } else if row.categoryID != nil && availableProducts.isEmpty {
                Text("该产品名称下暂无可选型号")
                    .font(.caption)
                    .foregroundColor(.secondary)
            }

            Picker("服务类型", selection: $row.contractType) {
                Text("销售服务").tag("sale")
                Text("维修服务").tag("repair")
            }

            Stepper("数量 \(row.quantity)", value: $row.quantity, in: 1...9999)

            HStack {
                Text("单价")
                Spacer()
                TextField("0.00", text: $row.price)
                    .keyboardType(.decimalPad)
                    .multilineTextAlignment(.trailing)
                    .frame(width: 120)
                Text("元")
                    .foregroundColor(.secondary)
            }

            HStack {
                Text("金额")
                    .foregroundColor(.secondary)
                Spacer()
                Text("¥\(Money.string(row.amount, decimals: true))")
                    .fontWeight(.semibold)
                    .foregroundColor(.blue)
            }

            TextField("备注（选填）", text: $row.description)
                .font(.caption)
        }
    }
}
