import SwiftUI

struct ServiceHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = ""

    private var tabs: [HubTab] {
        var items: [HubTab] = []
        if auth.can("service_list") {
            items.append(HubTab(id: "service", title: "售后服务", icon: "wrench.and.screwdriver"))
        }
        if auth.can("servicedetail_list") {
            items.append(HubTab(id: "detail", title: "维修记录", icon: "square.and.pencil"))
        }
        if auth.can("return_product_list") {
            items.append(HubTab(id: "return", title: "售后返件", icon: "shippingbox"))
        }
        if auth.can("flow_archive_list") || auth.can("flow_out_list") || auth.can("flow_return_list") {
            items.append(HubTab(id: "flow", title: "售后流转", icon: "arrow.triangle.swap"))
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
        case "service":
            ServiceListView()
        case "detail":
            ServiceDetailListView()
        case "return":
            ReturnProductListView()
        case "flow":
            FlowHubView()
        default:
            EmptyHubView(message: "当前账号没有售后模块的权限。")
        }
    }

    private var selectedTitle: String {
        tabs.first(where: { $0.id == selection })?.title ?? "售后"
    }

    private func ensureSelection() {
        if !tabs.contains(where: { $0.id == selection }) {
            selection = tabs.first?.id ?? ""
        }
    }
}
