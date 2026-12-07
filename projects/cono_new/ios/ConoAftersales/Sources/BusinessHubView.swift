import SwiftUI

struct BusinessHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = "contract"

    private var tabs: [ModuleTabItem] {
        var result: [ModuleTabItem] = []
        if auth.can("contract_list") { result.append(.init(id: "contract", title: "合同管理", icon: "doc.text", color: .blue)) }
        if auth.canAny(["contract_product", "contract_list"]) {
            result.append(.init(id: "contractProduct", title: "合同产品", icon: "doc.on.doc", color: .purple))
        }
        if auth.can("collection_list") { result.append(.init(id: "collection", title: "回款管理", icon: "yensign.circle", color: .green)) }
        if auth.can("invoice_list") { result.append(.init(id: "invoice", title: "发票管理", icon: "doc.plaintext", color: .orange)) }
        return result
    }

    var body: some View {
        NavigationView {
            VStack(spacing: 0) {
                GradientPageHeader(
                    title: "业务",
                    subtitle: tabs.first(where: { $0.id == selection })?.title ?? "业务单据",
                    icon: "briefcase.fill",
                    badges: tabs.map(\.icon)
                )
                .padding(.horizontal, 16)
                .padding(.top, 8)
                .padding(.bottom, 4)
                if !tabs.isEmpty {
                    ModuleTabBar(items: tabs, selection: $selection)
                    Group {
                        switch selection {
                        case "contractProduct": AdminListView(module: .contractProduct)
                        case "collection": CollectionListView()
                        case "invoice": InvoiceListView()
                        default: ContractListView()
                        }
                    }
                } else {
                    Text("当前账号没有业务单据模块的权限。")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            }
            .onAppear {
                if !tabs.contains(where: { $0.id == selection }) {
                    selection = tabs.first?.id ?? ""
                }
            }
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
