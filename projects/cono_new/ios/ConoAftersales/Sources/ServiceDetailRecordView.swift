import SwiftUI

struct ServiceDetailRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let recordID: Int
    let onChanged: () -> Void

    @State private var record: ServiceDetailRecord?
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if let record {
                Section("维修信息") {
                    InfoRow(title: "维修编号", value: record.serviceNumber)
                    InfoRow(title: "客户", value: record.customerName)
                    InfoRow(title: "产品名称", value: record.productcategoryName)
                    InfoRow(title: "产品型号", value: record.productModel)
                    InfoRow(title: "维修人", value: record.repairmanName)
                    InfoRow(title: "完成时间", value: record.repairDate)
                }

                Section("故障现象") {
                    Text(record.faultText.isEmpty ? "-" : record.faultText)
                        .font(.subheadline)
                }

                Section("故障原因") {
                    Text(record.faultReason.isEmpty ? "-" : record.faultReason)
                        .font(.subheadline)
                }

                Section("维修方法") {
                    Text(record.repairMethod.isEmpty ? "-" : record.repairMethod)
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
        .navigationTitle(record?.serviceNumber ?? "维修记录")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("servicedetail_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑", systemImage: "pencil")
                        }
                    }
                    if auth.can("servicedetail_delete") {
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
                ServiceDetailFormView(mode: .edit(record)) {
                    Task {
                        await load()
                        onChanged()
                    }
                }
            }
        }
        .confirmationDialog(
            "确认删除这条维修记录？",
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
            record = try await APIClient.shared.serviceDetail(id: recordID)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func deleteRecord() async {
        isDeleting = true
        do {
            try await APIClient.shared.deleteServiceDetail(id: recordID)
            onChanged()
            presentationMode.wrappedValue.dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
