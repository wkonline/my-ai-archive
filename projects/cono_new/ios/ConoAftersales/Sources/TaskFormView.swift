import SwiftUI

enum TaskFormMode {
    case create
    case edit(TaskRecord)

    var title: String {
        switch self {
        case .create: return "新派任务单"
        case .edit: return "编辑任务单"
        }
    }
}

private struct TaskDraftRow: Identifiable {
    let planID: Int
    let productcategory: String
    let product: String
    let planQuantity: Int?
    let taskedQuantity: Int?
    let remaining: Int
    var quantity: Int

    var id: Int { planID }
}

struct TaskFormView: View {
    @Environment(\.dismiss) private var dismiss

    let mode: TaskFormMode
    let onSaved: () -> Void

    @State private var date = Date()
    @State private var selectedProjectValue: String?
    @State private var projectOptions: [PendingContract] = []
    @State private var rows: [TaskDraftRow] = []

    @State private var isLoading = false
    @State private var isSaving = false
    @State private var errorMessage: String?

    init(mode: TaskFormMode, onSaved: @escaping () -> Void) {
        self.mode = mode
        self.onSaved = onSaved

        if case let .edit(record) = mode {
            _date = State(initialValue: DateOnly.date(from: record.date) ?? Date())
            _selectedProjectValue = State(initialValue: record.contract.map(String.init))
            _rows = State(initialValue: [
                TaskDraftRow(
                    planID: record.contract ?? 0,
                    productcategory: record.productcategory ?? "",
                    product: record.product ?? "",
                    planQuantity: record.planQuantity,
                    taskedQuantity: nil,
                    remaining: record.quantity ?? 1,
                    quantity: record.quantity ?? 1
                )
            ])
        }
    }

    var body: some View {
        NavigationView {
            Form {
                Section("任务单") {
                    DatePicker("下发日期", selection: $date, displayedComponents: .date)

                    Picker("项目编号", selection: $selectedProjectValue) {
                        Text("请选择").tag(String?.none)
                        ForEach(projectOptions) { option in
                            Text(option.label).tag(Optional(option.value))
                        }
                    }
                    .disabled(projectOptions.isEmpty)
                    .onChange(of: selectedProjectValue) { newValue in
                        guard let newValue else {
                            rows = []
                            return
                        }
                        if case let .edit(record) = mode,
                           newValue == record.contract.map(String.init),
                           !rows.isEmpty {
                            return
                        }
                        Task { await loadProducts(projectValue: newValue) }
                    }
                }

                Section {
                    if rows.isEmpty {
                        Text("选择项目编号后，自动带出可派单产品")
                            .font(.footnote)
                            .foregroundColor(.secondary)
                    } else {
                        ForEach($rows) { $row in
                            VStack(alignment: .leading, spacing: 6) {
                                Text("\($row.wrappedValue.productcategory) · \($row.wrappedValue.product)")
                                    .font(.subheadline)
                                    .fontWeight(.medium)
                                HStack(spacing: 10) {
                                    Text("计划 \($row.wrappedValue.planQuantity ?? 0)")
                                    Text("已派 \($row.wrappedValue.taskedQuantity ?? 0)")
                                    Text("剩余 \($row.wrappedValue.remaining)")
                                }
                                .font(.caption2)
                                .foregroundColor(.secondary)

                                HStack {
                                    Text("下单数量")
                                        .font(.caption)
                                        .foregroundColor(.secondary)
                                    Spacer()
                                    TextField("数量", value: $row.quantity, format: .number)
                                        .keyboardType(.numberPad)
                                        .multilineTextAlignment(.trailing)
                                        .frame(width: 90)
                                }
                            }
                            .padding(.vertical, 3)
                        }
                        .onDelete { offsets in
                            rows.remove(atOffsets: offsets)
                        }
                    }
                } header: {
                    Text("产品下单明细")
                } footer: {
                    if !rows.isEmpty {
                        Text("默认下单数量为剩余可派量，可修改；左滑可删除行。")
                    }
                }

                if isLoading {
                    Section {
                        HStack(spacing: 8) {
                            ProgressView()
                            Text("加载中…")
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
        selectedProjectValue != nil &&
        !rows.isEmpty &&
        rows.allSatisfy { $0.quantity > 0 }
    }

    private func loadOptions() async {
        isLoading = true
        do {
            projectOptions = try await APIClient.shared.pendingContracts()
            if case let .edit(record) = mode, let planID = record.contract,
               !projectOptions.contains(where: { $0.value == String(planID) }) {
                projectOptions.insert(PendingContract(
                    value: String(planID),
                    label: record.planNumber ?? "计划 \(planID)",
                    isTemp: record.isTempPlan ?? false,
                    customerName: record.customerName,
                    planCount: 1
                ), at: 0)
            }
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func loadProducts(projectValue: String) async {
        isLoading = true
        do {
            let products = try await APIClient.shared.pendingProducts(projectValue: projectValue)
            rows = products.map { item in
                let remaining = item.remainingQuantity ?? 0
                return TaskDraftRow(
                    planID: item.planID,
                    productcategory: item.productcategory ?? "",
                    product: item.product ?? "",
                    planQuantity: item.planQuantity,
                    taskedQuantity: item.taskedQuantity,
                    remaining: remaining,
                    quantity: max(remaining, 1)
                )
            }
            errorMessage = nil
        } catch {
            rows = []
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func save() async {
        guard selectedProjectValue != nil else {
            errorMessage = "请选择项目编号。"
            return
        }
        guard !rows.isEmpty else {
            errorMessage = "该项目暂无可下单产品。"
            return
        }
        guard rows.allSatisfy({ $0.quantity > 0 }) else {
            errorMessage = "下单数量必须大于 0。"
            return
        }

        let dateString = DateOnly.string(from: date)
        isSaving = true
        do {
            switch mode {
            case .create:
                for row in rows {
                    let payload = TaskPayload(
                        contract: row.planID,
                        date: dateString,
                        productcategory: row.productcategory,
                        product: row.product,
                        quantity: row.quantity
                    )
                    _ = try await APIClient.shared.createTask(payload)
                }
            case let .edit(record):
                guard let row = rows.first else { return }
                let payload = TaskPayload(
                    contract: row.planID,
                    date: dateString,
                    productcategory: row.productcategory,
                    product: row.product,
                    quantity: row.quantity
                )
                _ = try await APIClient.shared.updateTask(id: record.id, payload: payload)
            }
            onSaved()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isSaving = false
    }
}
