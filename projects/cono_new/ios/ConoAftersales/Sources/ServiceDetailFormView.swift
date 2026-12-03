import SwiftUI

enum ServiceDetailFormMode {
    case create
    case edit(ServiceDetailRecord)

    var title: String {
        switch self {
        case .create:
            return "新增维修记录"
        case .edit:
            return "编辑维修记录"
        }
    }
}

struct ServiceDetailFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: ServiceDetailFormMode
    let onSaved: () -> Void

    @State private var selectedCustomer: Customer?
    @State private var serviceID: Int?
    @State private var selectedService: ServiceOption?
    @State private var services: [ServiceOption] = []
    @State private var faultText = ""
    @State private var faultReason = ""
    @State private var repairMethod = ""
    @State private var repairDate = Date()

    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var showCustomerPicker = false

    init(mode: ServiceDetailFormMode, onSaved: @escaping () -> Void) {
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
                    productcategoryID: record.productcategory,
                    productID: record.product,
                    productcategoryName: record.productcategoryName,
                    productModel: record.productModel
                )
            }
            _serviceID = State(initialValue: record.service)
            _selectedService = State(initialValue: option)
            _services = State(initialValue: option.map { [$0] } ?? [])
            _faultText = State(initialValue: record.faultText)
            _faultReason = State(initialValue: record.faultReason)
            _repairMethod = State(initialValue: record.repairMethod)
            _repairDate = State(initialValue: DateOnly.date(from: record.repairDate) ?? Date())
        }
    }

    var body: some View {
        NavigationView {
            Form {
                Section("维修单") {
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
                        Text("该客户暂无待维修产品")
                            .font(.footnote)
                            .foregroundColor(.secondary)
                    }
                }

                Section("故障与维修") {
                    editor("故障现象", text: $faultText)
                    editor("故障原因", text: $faultReason)
                    editor("维修方法", text: $repairMethod)
                }

                Section("完成时间") {
                    DatePicker("维修完成时间", selection: $repairDate, displayedComponents: .date)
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
                CustomerPickerView(selected: $selectedCustomer, source: .serviceDetail)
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
        selectedCustomer != nil &&
        serviceID != nil &&
        selectedService != nil &&
        !faultText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !faultReason.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
        !repairMethod.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    private func editor(_ title: String, text: Binding<String>) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.caption)
                .foregroundColor(.secondary)
            TextEditor(text: text)
                .frame(minHeight: 82)
        }
    }

    private func loadServices(customerID: Int) async {
        isLoading = true
        do {
            services = try await APIClient.shared.serviceDetailServices(customerID: customerID)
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
        guard let customer = selectedCustomer,
              let serviceID,
              let selectedService else {
            errorMessage = "请选择客户和维修编号。"
            return
        }

        let payload = ServiceDetailPayload(
            customer: customer.id,
            service: serviceID,
            productcategory: selectedService.productcategoryID,
            product: selectedService.productID,
            faultText: faultText.trimmingCharacters(in: .whitespacesAndNewlines),
            faultReason: faultReason.trimmingCharacters(in: .whitespacesAndNewlines),
            repairMethod: repairMethod.trimmingCharacters(in: .whitespacesAndNewlines),
            repairDate: DateOnly.string(from: repairDate)
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createServiceDetail(payload)
            case let .edit(record):
                _ = try await APIClient.shared.updateServiceDetail(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
