import SwiftUI

struct FlowHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = ""

    private var tabs: [HubTab] {
        var items: [HubTab] = []
        if auth.can("flow_archive_list") {
            items.append(HubTab(id: "archive", title: "产品档案", icon: "cpu"))
        }
        if auth.can("flow_out_list") {
            items.append(HubTab(id: "out", title: "寄出登记", icon: "paperplane"))
        }
        if auth.can("flow_return_list") {
            items.append(HubTab(id: "return", title: "返回登记", icon: "arrow.uturn.backward"))
        }
        return items
    }

    var body: some View {
        VStack(spacing: 0) {
            HubTabBar(selection: $selection, tabs: tabs)
            Divider()
            content
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .onAppear { ensureSelection() }
        .onChange(of: tabs) { _ in ensureSelection() }
    }

    @ViewBuilder
    private var content: some View {
        switch selection {
        case "archive":
            ArchiveListView()
        case "out":
            FlowOutListView()
        case "return":
            FlowReturnListView()
        default:
            EmptyHubView(message: "当前账号没有售后流转模块的权限。")
        }
    }

    private func ensureSelection() {
        if !tabs.contains(where: { $0.id == selection }) {
            selection = tabs.first?.id ?? ""
        }
    }
}
