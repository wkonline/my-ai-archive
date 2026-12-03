import SwiftUI

struct BusinessHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = ""

    private var tabs: [HubTab] {
        var items: [HubTab] = []
        if auth.can("contract_list") {
            items.append(HubTab(id: "contract", title: "合同管理", icon: "doc.text"))
        }
        if auth.can("collection_list") {
            items.append(HubTab(id: "collection", title: "回款登记", icon: "yensign.circle"))
        }
        if auth.can("invoice_list") {
            items.append(HubTab(id: "invoice", title: "发票登记", icon: "doc.plaintext"))
        }
        return items
    }

    var body: some View {
        NavigationView {
            VStack(spacing: 0) {
                HubTabBar(selection: $selection, tabs: tabs)
                Divider()
                content
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            }
            .navigationTitle(selectedTitle)
            .navigationBarTitleDisplayMode(.inline)
            .onAppear { ensureSelection() }
            .onChange(of: tabs) { _ in ensureSelection() }
        }
        .navigationViewStyle(.stack)
    }

    @ViewBuilder
    private var content: some View {
        switch selection {
        case "contract":
            ContractListView()
        case "collection":
            CollectionListView()
        case "invoice":
            InvoiceListView()
        default:
            EmptyHubView(message: "当前账号没有业务单据模块的权限。")
        }
    }

    private var selectedTitle: String {
        tabs.first(where: { $0.id == selection })?.title ?? "业务"
    }

    private func ensureSelection() {
        if !tabs.contains(where: { $0.id == selection }) {
            selection = tabs.first?.id ?? ""
        }
    }
}

struct EmptyHubView: View {
    let message: String

    var body: some View {
        VStack(spacing: 12) {
            Image(systemName: "lock.doc")
                .font(.system(size: 36))
                .foregroundColor(.secondary)
            Text(message)
                .font(.subheadline)
                .foregroundColor(.secondary)
                .multilineTextAlignment(.center)
        }
        .padding(30)
    }
}
