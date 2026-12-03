import SwiftUI

struct TaskRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let taskID: Int
    let onChanged: () -> Void

    @State private var record: TaskRecord?
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if let record {
                Section("任务单信息") {
                    InfoRow(title: "项目编号", value: record.planNumber)
                    InfoRow(title: "客户", value: record.customerName)
                    InfoRow(title: "产品名称", value: record.productcategory)
                    InfoRow(title: "产品型号", value: record.product)
                    InfoRow(title: "计划数量", value: record.planQuantity.map(String.init))
                    InfoRow(title: "下单数量", value: record.quantity.map(String.init))
                    InfoRow(title: "下发日期", value: record.date)
                    InfoRow(title: "负责人", value: record.productionManName)
                }

                if let configuration = record.configuration, !configuration.isEmpty {
                    Section("配置信息") {
                        Text(configuration)
                            .font(.subheadline)
                    }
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
        .navigationTitle(record?.planNumber ?? "任务单")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("task_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑", systemImage: "pencil")
                        }
                    }
                    if auth.can("task_delete") {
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
                TaskFormView(mode: .edit(record)) {
                    Task {
                        await load()
                        onChanged()
                    }
                }
            }
        }
        .confirmationDialog(
            "确认删除这个任务单？",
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
            record = try await APIClient.shared.task(id: taskID)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func deleteRecord() async {
        isDeleting = true
        do {
            try await APIClient.shared.deleteTask(id: taskID)
            onChanged()
            presentationMode.wrappedValue.dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
