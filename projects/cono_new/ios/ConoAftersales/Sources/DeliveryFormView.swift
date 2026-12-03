import SwiftUI

enum DeliveryFormMode {
    case create
    case edit(DeliveryRecord)

    var title: String {
        switch self {
        case .create: return "新增发货"
        case .edit: return "编辑发货"
        }
    }
}

struct DeliveryFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: DeliveryFormMode
    let onSaved: () -> Void

    @State private var selectedCustomer: Customer?
    @State private var selectedContractID: Int?
    @State private var contracts: [ContractOption] = []
    @State private var date = Date()
    @State private var receiver = ""
    @State private var receiverPhone = ""
    @State private var receiverAddress = ""
    @State private var saveAsContact = false
    @State private var items: [DeliveryDraftItem] = []

    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?
    @State private var showCustomerPicker = false

    @State private var originalPlanID: Int?
    @State private var originalQuantity = 0

    init(mode: DeliveryFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(record) = mode {
            if let customerID = record.customer {
                _selectedCustomer = State(initialValue: Customer(
                    id: customerID,
                    companyName: record.customerName ?? ""
                ))
            }
            _selectedContractID = State(initialValue: record.contractId)
            _date = State(initialValue: DateOnly.date(from: record.date) ?? Date())
            _receiver = State(initialValue: record.contactPerson ?? "")
            _receiverPhone = State(initialValue: record.phone ?? "")
            _receiverAddress = State(initialValue: record.address ?? "")
            _originalPlanID = State(initialValue: record.contract)
            _originalQuantity = State(initialValue: record.quantity ?? 0)
        }
    }

    private var editingRecord: DeliveryRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var isEditing: Bool {
        editingRecord != nil
    }

    private var totalSend: Int {
        items.reduce(0) { $0 + $1.send }
    }

    var body: some View {
        NavigationView {
            Form {
                Section("客户与项目") {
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
                            if !isEditing {
                                Image(systemName: "chevron.right")
                                    .font(.caption)
                                    .foregroundColor(.secondary)
                            }
                        }
                    }
                    .disabled(isEditing)

                    Picker("项目编号", selection: $selectedContractID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(contracts) { contract in
                            Text(contract.contractNumber).tag(Optional(contract.id))
                        }
                    }
                    .disabled(isEditing || contracts.isEmpty)
                    .onChange(of: selectedContractID) { newValue in
                        guard !isEditing, let newValue else {
                            if !isEditing { items = [] }
                            return
                        }
                        Task { await loadContractItems(contractID: newValue, edit: false) }
                    }

                    DatePicker("发货日期", selection: $date, displayedComponents: .date)
                }

                Section("收货信息") {
                    TextField("收货人", text: $receiver)
                    TextField("联系电话", text: $receiverPhone)
                        .keyboardType(.phonePad)
                    TextField("收货地址", text: $receiverAddress)
                    Toggle("同时保存为客户联系人", isOn: $saveAsContact)
                }

                Section {
                    if isLoading {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载产品…")
                                .foregroundColor(.secondary)
                        }
                    } else if items.isEmpty {
                        Text(selectedContractID == nil ? "请先选择项目编号" : "该项目下暂无生产计划产品")
                            .font(.footnote)
                            .foregroundColor(.secondary)
                    } else {
                        ForEach($items) { $item in
                            VStack(alignment: .leading, spacing: 6) {
                                Text("\($item.productcategory.wrappedValue) · \($item.product.wrappedValue)")
                                    .font(.subheadline)
                                    .fontWeight(.medium)
                                HStack(spacing: 10) {
                                    Text("计划 \($item.planQuantity.wrappedValue)")
                                    Text("已发 \($item.delivered.wrappedValue)")
                                    Text("剩余 \($item.remaining.wrappedValue)")
                                    Text($item.unit.wrappedValue)
                                }
                                .font(.caption2)
                                .foregroundColor(.secondary)

                                Stepper(
                                    "本次发货 \($item.send.wrappedValue)",
                                    value: $item.send,
                                    in: 0...max($item.maxSend.wrappedValue, 0)
                                )
                                .font(.subheadline)
                            }
                            .padding(.vertical, 3)
                        }
                    }
                } header: {
                    Text("发货产品")
                } footer: {
                    if !items.isEmpty {
                        Text("本次合计发货：\(totalSend)")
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
                CustomerPickerView(selected: $selectedCustomer, source: .delivery)
            }
            .onChange(of: selectedCustomer) { customer in
                guard !isEditing else { return }
                selectedContractID = nil
                contracts = []
                items = []
                guard let customer else { return }
                Task { await loadContracts(customerID: customer.id) }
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
                Task { await loadInitialData() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private var canSave: Bool {
        selectedCustomer != nil &&
        selectedContractID != nil &&
        totalSend > 0
    }

    private func loadInitialData() async {
        guard let record = editingRecord else { return }
        if let customerID = record.customer {
            await loadContracts(customerID: customerID)
        }
        if let contractID = record.contractId {
            await loadContractItems(contractID: contractID, edit: true)
        }
    }

    private func loadContracts(customerID: Int) async {
        isLoading = true
        do {
            contracts = try await APIClient.shared.contracts(customerID: customerID)
            if let record = editingRecord, let contractID = record.contractId,
               !contracts.contains(where: { $0.id == contractID }) {
                contracts.insert(ContractOption(
                    id: contractID,
                    contractNumber: record.contractNumber ?? "合同 \(contractID)",
                    customer: record.customer,
                    customerName: record.customerName
                ), at: 0)
            }
            errorMessage = nil
        } catch {
            contracts = []
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func loadContractItems(contractID: Int, edit: Bool) async {
        isLoading = true
        do {
            let data = try await APIClient.shared.deliveryContractItems(contractID: contractID)
            if edit {
                let matching = data.items.filter { $0.plan == originalPlanID }
                items = matching.map { item in
                    let remaining = item.remaining ?? 0
                    return DeliveryDraftItem(
                        plan: item.plan,
                        productcategory: item.productcategory ?? "",
                        product: item.product ?? "",
                        unit: item.unit ?? "",
                        planQuantity: item.quantity ?? 0,
                        delivered: item.delivered ?? 0,
                        remaining: remaining,
                        maxSend: remaining + originalQuantity,
                        send: originalQuantity
                    )
                }
            } else {
                items = data.items.map { item in
                    let remaining = item.remaining ?? 0
                    return DeliveryDraftItem(
                        plan: item.plan,
                        productcategory: item.productcategory ?? "",
                        product: item.product ?? "",
                        unit: item.unit ?? "",
                        planQuantity: item.quantity ?? 0,
                        delivered: item.delivered ?? 0,
                        remaining: remaining,
                        maxSend: remaining,
                        send: 0
                    )
                }
            }

            if receiver.isEmpty { receiver = data.contactPerson ?? "" }
            if receiverPhone.isEmpty { receiverPhone = data.phone ?? "" }
            if receiverAddress.isEmpty { receiverAddress = data.address ?? "" }
            errorMessage = nil
        } catch {
            items = []
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard let customer = selectedCustomer, let contractID = selectedContractID else {
            errorMessage = "请选择客户和项目编号。"
            return
        }

        let selectedRows = items.filter { $0.send > 0 }
        guard !selectedRows.isEmpty else {
            errorMessage = "请至少填写一行发货数量。"
            return
        }

        let dateString = DateOnly.string(from: date)
        isSaving = true
        do {
            switch mode {
            case .create:
                let payload = DeliveryBatchPayload(
                    customer: customer.id,
                    contract: contractID,
                    date: dateString,
                    receiver: receiver,
                    receiverPhone: receiverPhone,
                    receiverAddress: receiverAddress,
                    saveAsContact: saveAsContact,
                    items: selectedRows.map {
                        DeliveryBatchItem(
                            plan: $0.plan,
                            quantity: $0.send,
                            productcategory: $0.productcategory,
                            product: $0.product
                        )
                    }
                )
                try await APIClient.shared.createDeliveryBatch(payload)
            case let .edit(record):
                guard let row = selectedRows.first else { return }
                let payload = DeliveryPayload(
                    customer: customer.id,
                    contract: row.plan,
                    date: dateString,
                    productcategory: row.productcategory,
                    product: row.product,
                    quantity: row.send,
                    receiver: receiver,
                    receiverPhone: receiverPhone,
                    receiverAddress: receiverAddress,
                    saveAsContact: saveAsContact
                )
                _ = try await APIClient.shared.updateDelivery(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
