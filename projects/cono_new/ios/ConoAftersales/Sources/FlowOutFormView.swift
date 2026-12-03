import SwiftUI

enum FlowOutFormMode {
    case create
    case edit(FlowOutRecord)

    var title: String {
        switch self {
        case .create: return "寄给客户登记"
        case .edit: return "编辑寄出登记"
        }
    }
}

struct FlowOutFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: FlowOutFormMode
    let onSaved: () -> Void

    @State private var flowNumber: String
    @State private var selectedArchiveID: Int?
    @State private var selectedCustomer: Customer?
    @State private var customerAddress: String
    @State private var contactName: String
    @State private var contactPhone: String
    @State private var shipDate: Date
    @State private var hasExpectedReturn: Bool
    @State private var expectedReturnDate: Date
    @State private var expressCompany: String
    @State private var expressNumber: String
    @State private var situation: String

    @State private var archives: [ArchiveOption] = []
    @State private var customers: [Customer] = []
    @State private var showCustomerPicker = false
    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: FlowOutFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved
        if case let .edit(record) = mode {
            _flowNumber = State(initialValue: record.flowNumber)
            _selectedArchiveID = State(initialValue: record.archive)
            _selectedCustomer = State(initialValue: record.customer.map {
                Customer(id: $0, companyName: record.customerName ?? "")
            })
            _customerAddress = State(initialValue: record.customerAddress ?? "")
            _contactName = State(initialValue: record.contactName ?? "")
            _contactPhone = State(initialValue: record.contactPhone ?? "")
            _shipDate = State(initialValue: DateOnly.date(from: record.shipDate) ?? Date())
            _hasExpectedReturn = State(initialValue: record.expectedReturnDate != nil)
            _expectedReturnDate = State(initialValue: DateOnly.date(from: record.expectedReturnDate ?? "") ?? Date())
            _expressCompany = State(initialValue: record.expressCompany ?? "")
            _expressNumber = State(initialValue: record.expressNumber ?? "")
            _situation = State(initialValue: record.situation ?? "")
        } else {
            _flowNumber = State(initialValue: "")
            _selectedArchiveID = State(initialValue: nil)
            _selectedCustomer = State(initialValue: nil)
            _customerAddress = State(initialValue: "")
            _contactName = State(initialValue: "")
            _contactPhone = State(initialValue: "")
            _shipDate = State(initialValue: Date())
            _hasExpectedReturn = State(initialValue: false)
            _expectedReturnDate = State(initialValue: Date())
            _expressCompany = State(initialValue: "")
            _expressNumber = State(initialValue: "")
            _situation = State(initialValue: "")
        }
    }

    private var editingRecord: FlowOutRecord? {
        if case let .edit(record) = mode { return record }
        return nil
    }

    private var selectedArchive: ArchiveOption? {
        archives.first(where: { $0.id == selectedArchiveID })
    }

    private var canSave: Bool {
        selectedArchiveID != nil && selectedCustomer != nil && !flowNumber.isEmpty
    }

    var body: some View {
        NavigationView {
            Form {
                Section("产品档案") {
                    TextField("流转编号", text: $flowNumber)
                        .disabled(true)
                    Picker("产品序列号", selection: $selectedArchiveID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(archives) { archive in
                            Text(archive.serialNumber).tag(Int?.some(archive.id))
                        }
                    }
                    .disabled(editingRecord != nil)

                    InfoRow(title: "产品名称", value: selectedArchive?.productcategoryName)
                    InfoRow(title: "产品型号", value: selectedArchive?.productModel)
                }

                Section("客户信息") {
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
                    TextField("客户地址", text: $customerAddress)
                    TextField("联系人", text: $contactName)
                    TextField("联系电话", text: $contactPhone)
                        .keyboardType(.phonePad)
                }

                Section("寄出信息") {
                    DatePicker("寄出日期", selection: $shipDate, displayedComponents: .date)
                        .onChange(of: shipDate) { _ in
                            Task { await refreshNumber() }
                        }
                    Toggle("预计返回日期", isOn: $hasExpectedReturn)
                    if hasExpectedReturn {
                        DatePicker("预计返回", selection: $expectedReturnDate, displayedComponents: .date)
                    }
                    TextField("快递公司", text: $expressCompany)
                    TextField("快递单号", text: $expressNumber)
                }

                Section("情况描述") {
                    TextEditor(text: $situation)
                        .frame(minHeight: 80)
                        .overlay(alignment: .topLeading) {
                            if situation.isEmpty {
                                Text("寄板缘由和判断")
                                    .font(.body)
                                    .foregroundColor(.secondary)
                                    .padding(.top, 8)
                                    .padding(.leading, 4)
                                    .allowsHitTesting(false)
                            }
                        }
                }

                if isLoading {
                    Section {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载档案与客户…")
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
            .onChange(of: selectedCustomer) { customer in
                guard let customer else { return }
                customerAddress = customer.address ?? customerAddress
                contactName = customer.contactPerson ?? ""
                contactPhone = customer.phone ?? contactPhone
                if let primary = customer.contacts?.first(where: { $0.isPrimary == true }) ?? customer.contacts?.first {
                    contactName = primary.name
                    if let phone = primary.phone, !phone.isEmpty {
                        contactPhone = phone
                    }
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
                Task { await load() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func load() async {
        guard archives.isEmpty else { return }
        isLoading = true
        do {
            async let archiveRows = APIClient.shared.availableProductArchives()
            async let customerRows = APIClient.shared.customerOptions()
            archives = try await archiveRows
            customers = try await customerRows
            if let record = editingRecord {
                if let id = record.archive, !archives.contains(where: { $0.id == id }) {
                    archives.insert(ArchiveOption(
                        id: id,
                        serialNumber: record.archiveSerial ?? "",
                        productModel: record.productModel,
                        productcategoryName: record.productcategoryName
                    ), at: 0)
                }
                if let customer = selectedCustomer {
                    customers.insert(customer, at: 0)
                }
            } else {
                await refreshNumber()
            }
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func refreshNumber() async {
        guard editingRecord == nil else { return }
        do {
            flowNumber = try await APIClient.shared.nextFlowNumber(
                shipDate: DateOnly.string(from: shipDate)
            )
        } catch {
            // 保存时后端仍会校验编号，不阻断填写
        }
    }

    private func save() async {
        guard let archiveID = selectedArchiveID, let customer = selectedCustomer else { return }
        isSaving = true
        let payload = FlowOutPayload(
            flowNumber: flowNumber,
            archive: archiveID,
            customer: customer.id,
            customerAddress: customerAddress,
            contactName: contactName,
            contactPhone: contactPhone,
            shipDate: DateOnly.string(from: shipDate),
            expectedReturnDate: hasExpectedReturn ? DateOnly.string(from: expectedReturnDate) : nil,
            expressCompany: expressCompany,
            expressNumber: expressNumber,
            situation: situation
        )
        do {
            if let record = editingRecord {
                _ = try await APIClient.shared.updateFlowOut(id: record.id, payload: payload)
            } else {
                _ = try await APIClient.shared.createFlowOut(payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
