import SwiftUI

enum InvoiceFormMode {
    case create
    case edit(InvoiceRecord)

    var title: String {
        switch self {
        case .create: return "新增发票"
        case .edit: return "编辑发票"
        }
    }
}

struct InvoiceFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: InvoiceFormMode
    let onSaved: () -> Void

    @State private var selectedCustomer: Customer?
    @State private var selectedContractID: Int?
    @State private var date: Date
    @State private var amount: String
    @State private var invoiceNumber: String
    @State private var contractOptions: [InvoiceContractOption] = []
    @State private var showCustomerPicker = false
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: InvoiceFormMode, onSaved: @escaping () -> Void) {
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
            _invoiceNumber = State(initialValue: record.invoiceNumber)
        } else {
            _selectedCustomer = State(initialValue: nil)
            _selectedContractID = State(initialValue: nil)
            _date = State(initialValue: Date())
            _amount = State(initialValue: "")
            _invoiceNumber = State(initialValue: "")
        }
    }

    private var editingRecord: InvoiceRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var amountValue: Double {
        Double(amount.replacingOccurrences(of: ",", with: ".")) ?? 0
    }

    private var canSave: Bool {
        selectedCustomer != nil &&
            selectedContractID != nil &&
            amountValue > 0 &&
            !invoiceNumber.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    var body: some View {
        NavigationView {
            Form {
                Section("发票信息") {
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
                            Text(option.contractNumber).tag(Optional(option.id))
                        }
                    }
                    .disabled(selectedCustomer == nil || contractOptions.isEmpty)

                    DatePicker("开票日期", selection: $date, displayedComponents: .date)

                    HStack {
                        Text("发票金额")
                        Spacer()
                        TextField("0.00", text: $amount)
                            .keyboardType(.decimalPad)
                            .multilineTextAlignment(.trailing)
                            .frame(width: 140)
                        Text("元")
                            .foregroundColor(.secondary)
                    }

                    TextField("发票号", text: $invoiceNumber)
                        .autocapitalization(.allCharacters)
                        .disableAutocorrection(true)
                }

                if let record = editingRecord {
                    Section("当前合同") {
                        InfoRow(title: "合同金额", value: "¥\(Money.string(record.contractTotalPrice ?? 0, decimals: true))")
                        InfoRow(title: "开票进度", value: "\(record.contractInvoiceRatio ?? 0)%")
                        InfoRow(title: "尾款", value: "¥\(Money.string(record.contractBalance ?? 0, decimals: true))")
                        InfoRow(title: "剩余未开发票", value: "¥\(Money.string(record.contractUninvoicedAmount ?? 0, decimals: true))")
                        InfoRow(title: "开票人", value: record.invoiceManName)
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
                CustomerPickerView(selected: $selectedCustomer, source: .invoice)
            }
            .onChange(of: selectedCustomer) { _ in
                selectedContractID = nil
                Task { await loadContracts() }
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
            var options = try await APIClient.shared.invoiceContracts(customerID: customer.id)
            if let record = editingRecord,
               !options.contains(where: { $0.id == record.contract }) {
                options.insert(InvoiceContractOption(
                    id: record.contract,
                    contractNumber: record.contractNumber ?? "合同 \(record.contract)"
                ), at: 0)
            }
            contractOptions = options
            errorMessage = nil
        } catch {
            contractOptions = []
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard let customer = selectedCustomer, let contractID = selectedContractID else {
            errorMessage = "请选择客户和合同。"
            return
        }
        guard amountValue > 0 else {
            errorMessage = "发票金额必须大于 0。"
            return
        }
        let number = invoiceNumber.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !number.isEmpty else {
            errorMessage = "请输入发票号。"
            return
        }

        let payload = InvoicePayload(
            customer: customer.id,
            contract: contractID,
            date: DateOnly.string(from: date),
            amount: amountValue,
            invoiceNumber: number
        )

        isSaving = true
        do {
            switch mode {
            case .create:
                _ = try await APIClient.shared.createInvoice(payload)
            case let .edit(record):
                _ = try await APIClient.shared.updateInvoice(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
