import SwiftUI

struct BusinessHubView: View {
    @EnvironmentObject private var auth: AuthStore

    var body: some View {
        NavigationView {
            List {
                Section("业务单据") {
                    if auth.can("contract_list") {
                        NavigationLink {
                            ContractListView()
                        } label: {
                            BusinessModuleRow(
                                icon: "doc.text",
                                color: .blue,
                                title: "合同管理",
                                subtitle: "合同金额、回款与开票进度"
                            )
                        }
                    }

                    if auth.can("collection_list") {
                        NavigationLink {
                            CollectionListView()
                        } label: {
                            BusinessModuleRow(
                                icon: "yensign.circle",
                                color: .green,
                                title: "回款登记",
                                subtitle: "按客户和合同登记回款"
                            )
                        }
                    }

                    if auth.can("invoice_list") {
                        NavigationLink {
                            InvoiceListView()
                        } label: {
                            BusinessModuleRow(
                                icon: "doc.plaintext",
                                color: .orange,
                                title: "发票登记",
                                subtitle: "开票金额、发票号与开票人"
                            )
                        }
                    }
                }

                if !auth.can("contract_list") && !auth.can("collection_list") && !auth.can("invoice_list") {
                    Text("当前账号没有业务单据模块的权限。")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("业务")
        }
        .navigationViewStyle(.stack)
    }
}

struct BusinessModuleRow: View {
    let icon: String
    let color: Color
    let title: String
    let subtitle: String

    var body: some View {
        HStack(spacing: 12) {
            ZStack {
                RoundedRectangle(cornerRadius: 10)
                    .fill(color.opacity(0.12))
                    .frame(width: 42, height: 42)
                Image(systemName: icon)
                    .font(.system(size: 19, weight: .medium))
                    .foregroundColor(color)
            }
            VStack(alignment: .leading, spacing: 3) {
                Text(title)
                    .font(.headline)
                Text(subtitle)
                    .font(.caption)
                    .foregroundColor(.secondary)
            }
        }
        .padding(.vertical, 4)
    }
}
