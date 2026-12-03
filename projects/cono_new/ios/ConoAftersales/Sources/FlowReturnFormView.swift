import SwiftUI

struct FlowReturnFormView: View {
    @Environment(\.dismiss) private var dismiss

    let presetFlowOutID: Int?
    let onSaved: () -> Void

    @State private var selectedFlowOutID: Int?
    @State private var actualReturnDate: Date
    @State private var isBoardSwapped: Bool
    @State private var newSerialNumber: String
    @State private var newCategoryID: Int?
    @State private var newProductID: Int?
    @State private var newHandlerID: Int?
    @State private var resultStatus: Int

    @State private var pending: [FlowOutOption] = []
    @State private var categories: [ProductCategory] = []
    @State private var allProducts: [Product] = []
    @State private var users: [UserOption] = []

    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(presetFlowOutID: Int?, onSaved: @escaping () -> Void) {
        self.presetFlowOutID = presetFlowOutID
        self.onSaved = onSaved
        _selectedFlowOutID = State(initialValue: presetFlowOutID)
        _actualReturnDate = State(initialValue: Date())
        _isBoardSwapped = State(initialValue: false)
        _newSerialNumber = State(initialValue: "")
        _newCategoryID = State(initialValue: nil)
        _newProductID = State(initialValue: nil)
        _newHandlerID = State(initialValue: nil)
        _resultStatus = State(initialValue: 1)
    }

    private var currentFlow: FlowOutOption? {
        pending.first(where: { $0.id == selectedFlowOutID })
    }

    private var newProducts: [Product] {
        guard let newCategoryID else { return allProducts }
        return allProducts.filter { $0.productcategory == newCategoryID }
    }

    private var canSave: Bool {
        guard selectedFlowOutID != nil else { return false }
        if isBoardSwapped {
            return !newSerialNumber.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
        return true
    }

    var body: some View {
        NavigationView {
            Form {
                Section("待返回单据") {
                    Picker("流转编号", selection: $selectedFlowOutID) {
                        Text("请选择").tag(Int?.none)
                        ForEach(pending) { flow in
                            Text(flow.flowNumber).tag(Int?.some(flow.id))
                        }
                    }
                    .onChange(of: selectedFlowOutID) { _ in
                        newSerialNumber = ""
                        newCategoryID = nil
                        newProductID = nil
                    }

                    DatePicker("实际返回日期", selection: $actualReturnDate, displayedComponents: .date)

                    if let flow = currentFlow {
                        InfoRow(title: "客户", value: flow.customerName)
                        InfoRow(title: "产品序列号", value: flow.serialNumber)
                        InfoRow(title: "产品型号", value: flow.productModel)
                        if let situation = flow.situation, !situation.isEmpty {
                            InfoRow(title: "情况描述", value: situation)
                        }
                    }
                }

                Section("是否换板") {
                    Picker("返回方式", selection: $isBoardSwapped) {
                        Text("未换板（原板返回）").tag(false)
                        Text("已换板（退回另一块板）").tag(true)
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()

                    if isBoardSwapped {
                        TextField("新序列号", text: $newSerialNumber)
                            .autocapitalization(.allCharacters)
                            .disableAutocorrection(true)

                        Picker("新产品名称", selection: $newCategoryID) {
                            Text("沿用原档案").tag(Int?.none)
                            ForEach(categories) { category in
                                Text(category.name).tag(Int?.some(category.id))
                            }
                        }
                        .onChange(of: newCategoryID) { _ in
                            if !newProducts.contains(where: { $0.id == newProductID }) {
                                newProductID = nil
                            }
                        }

                        Picker("新产品型号", selection: $newProductID) {
                            Text("沿用原档案").tag(Int?.none)
                            ForEach(newProducts) { product in
                                Text(product.model).tag(Int?.some(product.id))
                            }
                        }

                        Picker("新档案经手人", selection: $newHandlerID) {
                            Text("默认当前操作人").tag(Int?.none)
                            ForEach(users) { user in
                                Text(user.displayName).tag(Int?.some(user.id))
                            }
                        }
                    }
                }

                Section("返回后去向") {
                    Picker("返回后状态", selection: $resultStatus) {
                        Text("直接回公司库存").tag(1)
                        Text("需要送修（转维修中）").tag(2)
                    }
                    .pickerStyle(.inline)
                    .labelsHidden()

                    if resultStatus == 2 {
                        Text("保存后会自动生成售后服务单，客户、产品、电路板编号会自动带入，备注为「从售后流转过来」。")
                            .font(.caption)
                            .foregroundColor(.secondary)
                    }
                }

                if isLoading {
                    Section {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载待返回单据…")
                                .foregroundColor(.secondary)
                        }
                    }
                }
            }
            .navigationTitle("客户返回登记")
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
                Task { await load() }
            }
        }
        .navigationViewStyle(.stack)
    }

    private func load() async {
        guard pending.isEmpty else { return }
        isLoading = true
        do {
            async let pendingRows = APIClient.shared.pendingFlowOuts()
            async let categoryRows = APIClient.shared.categories()
            async let productRows = APIClient.shared.allProducts()
            async let userRows = APIClient.shared.users()
            pending = try await pendingRows
            categories = try await categoryRows
            allProducts = try await productRows
            users = try await userRows

            if let id = presetFlowOutID, !pending.contains(where: { $0.id == id }) {
                let detail = try await APIClient.shared.flowOut(id: id)
                pending.insert(FlowOutOption(
                    id: detail.id,
                    flowNumber: detail.flowNumber,
                    customerName: detail.customerName,
                    archiveId: detail.archive,
                    serialNumber: detail.archiveSerial,
                    productModel: detail.productModel,
                    productcategoryName: detail.productcategoryName,
                    shipDate: detail.shipDate,
                    expressNumber: detail.expressNumber,
                    situation: detail.situation
                ), at: 0)
            }
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard let flowOutID = selectedFlowOutID else { return }
        let serial = newSerialNumber.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        if isBoardSwapped && serial.isEmpty {
            errorMessage = "换板时必须填写新序列号"
            return
        }
        isSaving = true
        let payload = FlowReturnPayload(
            flowOut: flowOutID,
            actualReturnDate: DateOnly.string(from: actualReturnDate),
            isBoardSwapped: isBoardSwapped,
            resultStatus: resultStatus,
            newSerialNumber: isBoardSwapped ? serial : nil,
            newProductcategory: isBoardSwapped ? newCategoryID : nil,
            newProduct: isBoardSwapped ? newProductID : nil,
            newHandler: isBoardSwapped ? newHandlerID : nil
        )
        do {
            _ = try await APIClient.shared.createFlowReturn(payload)
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
