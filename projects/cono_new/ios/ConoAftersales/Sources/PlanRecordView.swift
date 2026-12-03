import SwiftUI

struct PlanRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let planID: Int
    let onChanged: () -> Void

    @State private var record: PlanRecord?
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if let record {
                Section("计划信息") {
                    InfoRow(title: "项目编号", value: record.planNumber)
                    InfoRow(title: "客户", value: record.customerName)
                    InfoRow(title: "产品名称", value: record.productcategoryName)
                    InfoRow(title: "产品型号", value: record.productModel)
                    InfoRow(title: "数量", value: "\(record.quantity) \(record.unitDisplay ?? "")")
                    InfoRow(title: "生产状态", value: record.statusText)
                    InfoRow(title: "已派单", value: "\(record.taskedQuantity ?? 0)")
                    InfoRow(title: "已发货", value: "\(record.deliveredQuantity ?? 0)")
                    InfoRow(title: "生效日期", value: record.effectiveDate)
                    InfoRow(title: "交货日期", value: record.deliveryDate)
                    InfoRow(title: "制单人", value: record.productionManName)
                }

                Section("详细配置") {
                    Text(record.configuration?.isEmpty == false ? record.configuration! : "无")
                        .font(.subheadline)
                }
            } else if isLoading {
                HStack {
                    Spacer()
                    ProgressView("加载中…")
                    Spacer()
                }
                .padding(.vertical, 40)
            } else {
                VStack(spacing: 10) {
                    Image(systemName: "exclamationmark.triangle")
                        .font(.system(size: 30))
                        .foregroundColor(.orange)
                    Text(errorMessage ?? "加载失败")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .multilineTextAlignment(.center)
                    Button("重试") {
                        Task { await load() }
                    }
                }
                .frame(maxWidth: .infinity)
                .padding(.vertical, 40)
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(record?.planNumber ?? "生产计划")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("plan_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑", systemImage: "pencil")
                        }
                    }
                    if auth.can("plan_delete") {
                        Button(role: .destructive) {
                            showDeleteConfirm = true
                        } label: {
                            Label("删除", systemImage: "trash")
                        }
                    }
                } label: {
                    Image(systemName: "ellipsis.circle")
                }
                .disabled(record == nil || isDeleting)
            }
        }
        .onAppear {
            if record == nil {
                Task { await load() }
            }
        }
        .sheet(isPresented: $showEdit) {
            if let record {
                PlanFormView(mode: .edit(record)) {
                    Task {
                        await load()
                        onChanged()
                    }
                }
            }
        }
        .confirmationDialog(
            "确认删除这个生产计划？",
            isPresented: $showDeleteConfirm,
            titleVisibility: .visible
        ) {
            Button("删除", role: .destructive) {
                Task { await deleteRecord() }
            }
            Button("取消", role: .cancel) {}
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

    private func load() async {
        isLoading = true
        do {
            record = try await APIClient.shared.plan(id: planID)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func deleteRecord() async {
        isDeleting = true
        do {
            try await APIClient.shared.deletePlan(id: planID)
            onChanged()
            presentationMode.wrappedValue.dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
