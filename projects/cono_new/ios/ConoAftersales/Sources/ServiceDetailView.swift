import SwiftUI

struct ServiceDetailView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.presentationMode) private var presentationMode

    let serviceID: Int
    let onChanged: () -> Void

    @State private var service: Service?
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if let service {
                Section("客户与产品") {
                    InfoRow(title: "客户", value: service.customerName)
                    InfoRow(title: "产品名称", value: service.productcategoryName)
                    InfoRow(title: "产品型号", value: service.productModel)
                    InfoRow(title: "产品编号", value: service.productNumber)
                }

                Section("售后状态") {
                    InfoRow(title: "质保状态", value: service.warrantyDisplay)
                    InfoRow(title: "售后完结", value: service.warrantyEndDisplay)
                    InfoRow(title: "返件状态", value: service.returnStatusDisplay)
                    InfoRow(title: "接收日期", value: service.date)
                    InfoRow(title: "责任人", value: service.repairmanName)
                }

                Section("备注") {
                    Text(service.description?.isEmpty == false ? service.description! : "无")
                        .font(.subheadline)
                        .foregroundColor(service.description?.isEmpty == false ? .primary : .secondary)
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
        .navigationTitle(service?.serviceNumber ?? "售后详情")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .navigationBarTrailing) {
                Menu {
                    if auth.can("service_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑", systemImage: "pencil")
                        }
                    }
                    if auth.can("service_delete") {
                        Button(role: .destructive) {
                            showDeleteConfirm = true
                        } label: {
                            Label("删除", systemImage: "trash")
                        }
                    }
                } label: {
                    Image(systemName: "ellipsis.circle")
                }
                .disabled(service == nil || isDeleting)
            }
        }
        .onAppear {
            if service == nil {
                Task { await load() }
            }
        }
        .sheet(isPresented: $showEdit) {
            if let service {
                ServiceFormView(mode: .edit(service)) {
                    Task {
                        await load()
                        onChanged()
                    }
                }
            }
        }
        .confirmationDialog(
            "确认删除这条售后记录？",
            isPresented: $showDeleteConfirm,
            titleVisibility: .visible
        ) {
            Button("删除", role: .destructive) {
                Task { await deleteService() }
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
            service = try await APIClient.shared.service(id: serviceID)
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
        isLoading = false
    }

    private func deleteService() async {
        isDeleting = true
        do {
            try await APIClient.shared.deleteService(id: serviceID)
            onChanged()
            presentationMode.wrappedValue.dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
