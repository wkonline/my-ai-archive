import SwiftUI

enum ServiceFormMode {
    case create
    case edit(Service)

    var title: String {
        switch self {
        case .create:
            return "新增售后"
        case .edit:
            return "编辑售后"
        }
    }
}

struct ServiceFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: ServiceFormMode
    let onSaved: () -> Void

    @State private var serviceNumber = ""
    @State private var selectedCustomer: Customer?
    @State private var categoryID: Int?
    @State private var productID: Int?
    @State private var productNumber = ""
    @State private var warranty = 1
    @State private var date = Date()
    @State private var description = ""

    @State private var categories: [ProductCategory] = []
    @State private var products: [Product] = []
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var hasLoaded = false
    @State private var errorMessage: String?
    @State private var showCustomerPicker = false

    init(mode: ServiceFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(service) = mode {
            _serviceNumber = State(initialValue: service.serviceNumber)
            _selectedCustomer = State(initialValue: service.customerName.map {
                Customer(id: service.customer, companyName: $0)
            })
            _categoryID = State(initialValue: service.productcategory)
            _productID = State(initialValue: service.product)
            _productNumber = State(initialValue: service.productNumber ?? "")
            _warranty = State(initialValue: service.warranty)
            _date = State(initialValue: DateOnly.date(from: service.date) ?? Date())
            _description = State(initialValue: service.description ?? "")
        }
    }

    var body: some View {
        NavigationView {
            Form {
                Section("维修单") {
                    HStack {
                        Text("维修编号")
                        Spacer()
                        Text(serviceNumber.isEmpty ? "保存时自动生成" : serviceNumber)
                            .foregroundColor(.secondary)
                    }
                    if isLoading {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载中…")
                                .foregroundColor(.secondary)
                        }
                    }
                }

                Section("客户与产品") {
                    Button {
                        showCustomerPicker = true
                    } label: {
                        HStack {
                            Text("客户")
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

                    Picker("产品名称", selection: $categoryID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(categories) { category in
                            Text(category.name).tag(Optional(category.id))
                        }
                    }
                    .onChange(of: categoryID) { newValue in
                        productID = nil
                        products = []
                        if let newValue {
                            Task { await loadProducts(categoryID: newValue) }
                        }
                    }

                    Picker("产品型号", selection: $productID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(products) { product in
                            Text(product.model).tag(Optional(product.id))
                        }
                    }
                    .disabled(categoryID == nil)

                    TextField("产品编号（可选）", text: $productNumber)
                        .autocapitalization(.none)
                        .disableAutocorrection(true)
                }

                Section("售后信息") {
                    Picker("质保状态", selection: $warranty) {
                        Text("质保外").tag(1)
                        Text("质保内").tag(2)
                    }

                    DatePicker("接收日期", selection: $date, displayedComponents: .date)

                    TextField("备注（可选）", text: $description)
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
                CustomerPickerView(selected: $selectedCustomer)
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
                guard !hasLoaded else { return }
                hasLoaded = true
                Task { await loadInitial() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private var canSave: Bool {
        selectedCustomer != nil && categoryID != nil && productID != nil
    }

    private func loadInitial() async {
        isLoading = true
        do {
            categories = try await APIClient.shared.categories()

            if case .create = mode {
                serviceNumber = (try? await APIClient.shared.nextNumber()) ?? ""
            }

            if let categoryID {
                products = try await APIClient.shared.products(categoryID: categoryID)
            }

            if case let .edit(service) = mode,
               let productID,
               !products.contains(where: { $0.id == productID }) {
                products.append(Product(
                    id: productID,
                    model: service.productModel ?? "当前型号",
                    unit: nil,
                    productcategory: service.productcategory,
                    categoryName: service.productcategoryName
                ))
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
        guard let selectedCustomer, let categoryID, let productID else {
            errorMessage = "请选择客户、产品名称和产品型号。"
            return
        }

        let payload = ServicePayload(
            customer: selectedCustomer.id,
            productcategory: categoryID,
            product: productID,
            serviceNumber: serviceNumber.trimmingCharacters(in: .whitespacesAndNewlines),
            productNumber: productNumber.trimmingCharacters(in: .whitespacesAndNewlines),
            warranty: warranty,
            date: DateOnly.string(from: date),
            description: description.trimmingCharacters(in: .whitespacesAndNewlines)
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createService(payload)
            case let .edit(service):
                _ = try await APIClient.shared.updateService(id: service.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
