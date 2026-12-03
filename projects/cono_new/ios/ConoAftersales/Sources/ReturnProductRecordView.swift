import SwiftUI

struct ReturnProductRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let recordID: Int
    let onChanged: () -> Void

    @State private var record: ReturnProductRecord?
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if let record {
                Section("返件信息") {
                    InfoRow(title: "维修编号", value: record.serviceNumber)
                    InfoRow(title: "客户", value: record.customerName)
                    InfoRow(title: "产品名称", value: record.productcategoryName)
                    InfoRow(title: "产品型号", value: record.productModel)
                    InfoRow(title: "返件日期", value: record.date)
                    InfoRow(title: "发货人", value: record.userName)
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
        .navigationTitle(record?.serviceNumber ?? "返件记录")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("return_product_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑", systemImage: "pencil")
                        }
                    }
                    if auth.can("return_product_delete") {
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
                ReturnProductFormView(mode: .edit(record)) {
                    Task {
                        await load()
                        onChanged()
                    }
                }
            }
        }
        .confirmationDialog(
            "确认删除这条返件记录？删除后售后单会恢复为未发货。",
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
            record = try await APIClient.shared.returnProduct(id: recordID)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func deleteRecord() async {
        isDeleting = true
        do {
            try await APIClient.shared.deleteReturnProduct(id: recordID)
            onChanged()
            presentationMode.wrappedValue.dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
