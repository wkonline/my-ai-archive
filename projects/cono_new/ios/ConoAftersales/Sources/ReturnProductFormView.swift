import SwiftUI

enum ReturnProductFormMode {
    case create
    case edit(ReturnProductRecord)

    var title: String {
        switch self {
        case .create:
            return "新增返件"
        case .edit:
            return "编辑返件"
        }
    }
}

struct ReturnProductFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: ReturnProductFormMode
    let onSaved: () -> Void

    @State private var selectedCustomer: Customer?
    @State private var serviceID: Int?
    @State private var selectedService: ServiceOption?
    @State private var services: [ServiceOption] = []
    @State private var date = Date()

    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var showCustomerPicker = false

    init(mode: ReturnProductFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(record) = mode {
            if let customerID = record.customer {
                _selectedCustomer = State(initialValue: Customer(
                    id: customerID,
                    companyName: record.customerName ?? ""
                ))
            }
            let option = record.service.map {
                ServiceOption(
                    id: $0,
                    serviceNumber: record.serviceNumber ?? "",
                    productcategoryID: nil,
                    productID: nil,
                    productcategoryName: record.productcategoryName,
                    productModel: record.productModel
                )
            }
            _serviceID = State(initialValue: record.service)
            _selectedService = State(initialValue: option)
            _services = State(initialValue: option.map { [$0] } ?? [])
            _date = State(initialValue: DateOnly.date(from: record.date) ?? Date())
        }
    }

    var body: some View {
        NavigationView {
            Form {
                Section("返件信息") {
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

                    Picker("维修编号", selection: $serviceID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(services) { service in
                            Text(service.displayLabel).tag(Optional(service.id))
                        }
                    }
                    .disabled(selectedCustomer == nil || services.isEmpty)
                    .onChange(of: serviceID) { newValue in
                        selectedService = services.first { $0.id == newValue }
                    }

                    if let selectedService {
                        InfoRow(title: "产品名称", value: selectedService.productcategoryName)
                        InfoRow(title: "产品型号", value: selectedService.productModel)
                    }

                    if isLoading {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载中…")
                                .foregroundColor(.secondary)
                        }
                    } else if selectedCustomer != nil && services.isEmpty {
                        Text("该客户暂无可返件产品")
                            .font(.footnote)
                            .foregroundColor(.secondary)
                    }
                }

                Section("日期") {
                    DatePicker("返件日期", selection: $date, displayedComponents: .date)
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
                CustomerPickerView(selected: $selectedCustomer, source: .returnProduct)
            }
            .onChange(of: selectedCustomer) { customer in
                guard let customer else {
                    services = []
                    serviceID = nil
                    selectedService = nil
                    return
                }
                services = []
                serviceID = nil
                selectedService = nil
                Task { await loadServices(customerID: customer.id) }
            }
            .alert("提示", isPresented: Binding(
                get: { errorMessage != nil },
                set: { if !$0 { errorMessage = nil } }
            )) {
                Button("好", role: .cancel) {}
            } message: {
                Text(errorMessage ?? "")
            }
        }
        .navigationViewStyle(.stack)
    }

    private var canSave: Bool {
        selectedCustomer != nil && serviceID != nil && selectedService != nil
    }

    private func loadServices(customerID: Int) async {
        isLoading = true
        do {
            services = try await APIClient.shared.returnProductServices(customerID: customerID)
            if let selectedService, !services.contains(where: { $0.id == selectedService.id }) {
                services.insert(selectedService, at: 0)
            }
            errorMessage = nil
        } catch {
            services = []
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard let customer = selectedCustomer, let serviceID else {
            errorMessage = "请选择客户和维修编号。"
            return
        }

        let payload = ReturnProductPayload(
            customer: customer.id,
            service: serviceID,
            date: DateOnly.string(from: date)
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createReturnProduct(payload)
            case let .edit(record):
                _ = try await APIClient.shared.updateReturnProduct(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
