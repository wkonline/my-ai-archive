import SwiftUI

struct ContractRecordView: View {
    @EnvironmentObject private var auth: AuthStore
    @Environment(\.dismiss) private var dismiss

    let contractID: Int
    let onChanged: () -> Void

    @State private var record: ContractRecord?
    @State private var products: [ContractProductRecord] = []
    @State private var isLoading = true
    @State private var errorMessage: String?
    @State private var showEdit = false
    @State private var showDeleteConfirm = false
    @State private var isDeleting = false

    var body: some View {
        List {
            if isLoading {
                HStack {
                    Spacer()
                    ProgressView("加载中…")
                    Spacer()
                }
                .padding(.vertical, 30)
            } else if let record {
                Section("合同信息") {
                    InfoRow(title: "合同编号", value: record.contractNumber)
                    InfoRow(title: "客户名称", value: record.customerName)
                    InfoRow(title: "合同日期", value: record.date)
                    InfoRow(title: "业务经理", value: record.salerName)
                    InfoRow(title: "合同数量", value: "\(record.quantity)")
                }

                Section("金额与状态") {
                    HStack {
                        Text("合同金额")
                            .foregroundColor(.secondary)
                        Spacer()
                        Text("¥\(Money.string(record.totalPrice, decimals: true))")
                            .fontWeight(.semibold)
                    }
                    HStack {
                        Text("已回款")
                            .foregroundColor(.secondary)
                        Spacer()
                        Text("¥\(Money.string(record.totalCollection ?? 0, decimals: true))")
                    }
                    HStack {
                        Text("已开票")
                            .foregroundColor(.secondary)
                        Spacer()
                        Text("¥\(Money.string(record.totalInvoice ?? 0, decimals: true))")
                    }
                    HStack {
                        Text("尾款")
                            .foregroundColor(.secondary)
                        Spacer()
                        Text("¥\(Money.string(record.outstandingBalance ?? 0, decimals: true))")
                            .foregroundColor((record.outstandingBalance ?? 0) > 0 ? .red : .green)
                    }
                    HStack(spacing: 8) {
                        StatusBadge(
                            text: record.paymentCompleted ? "货款已结清" : "货款未结清",
                            color: record.paymentCompleted ? .green : .orange
                        )
                        StatusBadge(
                            text: record.invoiceCompleted ? "发票已结清" : "发票未结清",
                            color: record.invoiceCompleted ? .green : .orange
                        )
                    }
                    VStack(alignment: .leading, spacing: 5) {
                        Text("回款进度 \(record.paymentRatio ?? 0)%")
                            .font(.caption)
                            .foregroundColor(.secondary)
                        ProgressView(value: record.paymentProgress)
                            .tint(record.paymentCompleted ? .green : .blue)
                        Text("开票进度 \(record.invoiceRatio ?? 0)%")
                            .font(.caption)
                            .foregroundColor(.secondary)
                        ProgressView(value: record.invoiceProgress)
                            .tint(record.invoiceCompleted ? .green : .orange)
                    }
                    .padding(.vertical, 2)
                }

                Section("产品明细") {
                    if products.isEmpty {
                        Text("暂无产品明细")
                            .foregroundColor(.secondary)
                    } else {
                        ForEach(products) { item in
                            VStack(alignment: .leading, spacing: 5) {
                                HStack {
                                    Text(item.categoryName ?? "-")
                                        .font(.subheadline)
                                        .fontWeight(.medium)
                                    Spacer()
                                    Text(item.contractType == "repair" ? "维修" : "销售")
                                        .font(.caption2)
                                        .foregroundColor(item.contractType == "repair" ? .orange : .green)
                                }
                                HStack {
                                    Text(item.productModel ?? "-")
                                    Spacer()
                                    Text("\(item.quantity) \(item.unit ?? "") × ¥\(Money.string(item.price, decimals: true))")
                                }
                                .font(.caption)
                                .foregroundColor(.secondary)
                                HStack {
                                    Text(item.description?.isEmpty == false ? item.description! : "")
                                        .font(.caption2)
                                        .foregroundColor(.secondary)
                                        .lineLimit(2)
                                    Spacer()
                                    Text("¥\(Money.string(item.totalPrice, decimals: true))")
                                        .font(.caption)
                                        .fontWeight(.semibold)
                                }
                            }
                            .padding(.vertical, 3)
                        }
                    }
                }

                if let remark = record.remark, !remark.isEmpty {
                    Section("备注") {
                        Text(remark)
                            .font(.subheadline)
                    }
                }

                if let attachment = record.attachment, !attachment.isEmpty {
                    Section("附件") {
                        Text(attachment.split(separator: "/").last.map(String.init) ?? attachment)
                            .font(.subheadline)
                            .foregroundColor(.blue)
                    }
                }

                Section {
                    if auth.can("contract_edit") {
                        Button {
                            showEdit = true
                        } label: {
                            Label("编辑合同", systemImage: "square.and.pencil")
                        }
                    }
                    if auth.can("contract_delete") {
                        Button(role: .destructive) {
                            showDeleteConfirm = true
                        } label: {
                            if isDeleting {
                                HStack {
                                    ProgressView()
                                    Text("删除中…")
                                }
                            } else {
                                Label("删除合同", systemImage: "trash")
                            }
                        }
                        .disabled(isDeleting)
                    }
                }
            } else {
                Text(errorMessage ?? "合同加载失败")
                    .foregroundColor(.secondary)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 40)
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(record?.contractNumber ?? "合同详情")
        .navigationBarTitleDisplayMode(.inline)
        .sheet(isPresented: $showEdit) {
            if let record {
                ContractFormView(mode: .edit(record)) {
                    Task { await load() }
                    onChanged()
                }
            }
        }
        .alert("提示", isPresented: Binding(
            get: { errorMessage != nil && record != nil },
            set: { if !$0 { errorMessage = nil } }
        )) {
            Button("好", role: .cancel) {}
        } message: {
            Text(errorMessage ?? "")
        }
        .confirmationDialog("确定删除这份合同吗？", isPresented: $showDeleteConfirm, titleVisibility: .visible) {
            Button("删除", role: .destructive) {
                Task { await deleteContract() }
            }
            Button("取消", role: .cancel) {}
        }
        .task { await load() }
    }

    private func load() async {
        isLoading = true
        do {
            async let recordTask = APIClient.shared.contract(id: contractID)
            async let productsTask = APIClient.shared.contractProducts(contractID: contractID)
            let (loadedRecord, loadedProducts) = try await (recordTask, productsTask)
            record = loadedRecord
            products = loadedProducts
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
            if record == nil {
                do {
                    record = try await APIClient.shared.contract(id: contractID)
                } catch {
                    // 保留原始错误
                }
            }
        }
        isLoading = false
    }

    private func deleteContract() async {
        isDeleting = true
        do {
            try await APIClient.shared.deleteContract(id: contractID)
            onChanged()
            dismiss()
        } catch {
            errorMessage = error.localizedDescription
        }
        isDeleting = false
    }
}
