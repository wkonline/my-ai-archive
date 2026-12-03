import SwiftUI

struct ProductionHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = ""

    private var tabs: [HubTab] {
        var items: [HubTab] = []
        if auth.can("plan_list") {
            items.append(HubTab(id: "plan", title: "生产计划", icon: "calendar"))
        }
        if auth.can("task_list") {
            items.append(HubTab(id: "task", title: "派任务单", icon: "paperplane"))
        }
        if auth.can("delivery_list") {
            items.append(HubTab(id: "delivery", title: "发货信息", icon: "shippingbox"))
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
        case "plan":
            PlanListView()
        case "task":
            TaskListView()
        case "delivery":
            DeliveryListView()
        default:
            EmptyHubView(message: "当前账号没有生产交付模块的权限。")
        }
    }

    private var selectedTitle: String {
        tabs.first(where: { $0.id == selection })?.title ?? "生产"
    }

    private func ensureSelection() {
        if !tabs.contains(where: { $0.id == selection }) {
            selection = tabs.first?.id ?? ""
        }
    }
}
