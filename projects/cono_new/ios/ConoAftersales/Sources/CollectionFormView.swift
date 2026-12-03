import SwiftUI

enum CollectionFormMode {
    case create
    case edit(CollectionRecord)

    var title: String {
        switch self {
        case .create: return "新增回款"
        case .edit: return "编辑回款"
        }
    }
}

struct CollectionFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: CollectionFormMode
    let onSaved: () -> Void

    @State private var selectedCustomer: Customer?
    @State private var selectedContractID: Int?
    @State private var date: Date
    @State private var amount: String
    @State private var collectionMethod: Int
    @State private var contractOptions: [CollectionContractOption] = []
    @State private var showCustomerPicker = false
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: CollectionFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(record) = mode {
            _selectedCustomer = State(initialValue: Customer(
                id: record.customer,
                companyName: record.customerName ?? ""
            ))
            _selectedContractID = State(initialValue: record.contract)
            _date = State(initialValue: DateOnly.date(from: record.date) ?? Date())
            _amount = State(initialValue: String(format: "%.2f", record.amount))
            _collectionMethod = State(initialValue: record.collectionMethod)
        } else {
            _selectedCustomer = State(initialValue: nil)
            _selectedContractID = State(initialValue: nil)
            _date = State(initialValue: Date())
            _amount = State(initialValue: "")
            _collectionMethod = State(initialValue: 1)
        }
    }

    private var editingRecord: CollectionRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var amountValue: Double {
        Double(amount.replacingOccurrences(of: ",", with: ".")) ?? 0
    }

    private var canSave: Bool {
        selectedCustomer != nil && selectedContractID != nil && amountValue > 0
    }

    var body: some View {
        NavigationView {
            Form {
                Section("回款信息") {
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

                    Picker("合同编号", selection: $selectedContractID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(contractOptions) { option in
                            Text("\(option.contractNumber)  欠款 ¥\(Money.string(option.balance))")
                                .tag(Optional(option.id))
                        }
                    }
                    .disabled(selectedCustomer == nil || contractOptions.isEmpty)

                    DatePicker("回款日期", selection: $date, displayedComponents: .date)

                    HStack {
                        Text("回款金额")
                        Spacer()
                        TextField("0.00", text: $amount)
                            .keyboardType(.decimalPad)
                            .multilineTextAlignment(.trailing)
                            .frame(width: 140)
                        Text("元")
                            .foregroundColor(.secondary)
                    }

                    Picker("回款方式", selection: $collectionMethod) {
                        ForEach(CollectionMethod.options, id: \.id) { option in
                            Text(option.title).tag(option.id)
                        }
                    }
                }

                if let record = editingRecord {
                    Section("当前合同") {
                        InfoRow(title: "合同金额", value: "¥\(Money.string(record.contractTotalPrice ?? 0, decimals: true))")
                        InfoRow(title: "欠款余额", value: "¥\(Money.string(record.contractBalance ?? 0, decimals: true))")
                        InfoRow(title: "累计回款比例", value: "\(record.collectionRatio ?? 0)%")
                    }
                }

                if isLoading {
                    Section {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载合同…")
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
                CustomerPickerView(selected: $selectedCustomer, source: .collection)
            }
            .onChange(of: selectedCustomer) { _ in
                selectedContractID = nil
                amount = ""
                Task { await loadContracts() }
            }
            .onChange(of: selectedContractID) { newValue in
                guard let newValue,
                      let option = contractOptions.first(where: { $0.id == newValue }) else { return }
                amount = String(format: "%.2f", option.balance)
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
                Task { await loadContracts() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func loadContracts() async {
        guard let customer = selectedCustomer else {
            contractOptions = []
            return
        }
        isLoading = true
        do {
            var options = try await APIClient.shared.collectionContracts(customerID: customer.id)
            if let record = editingRecord,
               !options.contains(where: { $0.id == record.contract }) {
                options.insert(CollectionContractOption(
                    id: record.contract,
                    contractNumber: record.contractNumber ?? "合同 \(record.contract)",
                    balance: record.contractBalance ?? 0
                ), at: 0)
            }
            contractOptions = options
            if editingRecord != nil, selectedContractID == nil {
                selectedContractID = recordContractID
            }
            errorMessage = nil
        } catch {
            contractOptions = []
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private var recordContractID: Int? {
        if case let .edit(record) = mode { return record.contract }
        return nil
    }

    private func save() async {
        guard let customer = selectedCustomer, let contractID = selectedContractID else {
            errorMessage = "请选择客户和合同。"
            return
        }
        guard amountValue > 0 else {
            errorMessage = "回款金额必须大于 0。"
            return
        }

        let payload = CollectionPayload(
            customer: customer.id,
            contract: contractID,
            date: DateOnly.string(from: date),
            amount: amountValue,
            collectionMethod: collectionMethod
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createCollection(payload)
            case let .edit(record):
                _ = try await APIClient.shared.updateCollection(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
