import SwiftUI

struct DeliveryRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let deliveryID: Int
    let onChanged: () -> Void

    @State private var record: DeliveryRecord?
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if let record {
                Section("发货信息") {
                    InfoRow(title: "客户", value: record.customerName)
                    InfoRow(title: "发货日期", value: record.date)
                    InfoRow(title: "项目编号", value: record.contractNumber)
                    InfoRow(title: "产品名称", value: record.productcategory)
                    InfoRow(title: "产品型号", value: record.product)
                    InfoRow(title: "数量", value: record.quantity.map(String.init))
                    InfoRow(title: "发货人", value: record.deliveryManName)
                }

                Section("收货信息") {
                    InfoRow(title: "收货人", value: record.contactPerson)
                    InfoRow(title: "联系电话", value: record.phone)
                    InfoRow(title: "收货地址", value: record.address)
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
        .navigationTitle(record?.contractNumber ?? "发货信息")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("delivery_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑", systemImage: "pencil")
                        }
                    }
                    if auth.can("delivery_delete") {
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
                DeliveryFormView(mode: .edit(record)) {
                    Task {
                        await load()
                        onChanged()
                    }
                }
            }
        }
        .confirmationDialog(
            "确认删除这条发货记录？",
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
            record = try await APIClient.shared.delivery(id: deliveryID)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func deleteRecord() async {
        isDeleting = true
        do {
            try await APIClient.shared.deleteDelivery(id: deliveryID)
            onChanged()
            presentationMode.wrappedValue.dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
