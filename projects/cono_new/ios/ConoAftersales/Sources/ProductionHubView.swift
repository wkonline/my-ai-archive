import SwiftUI

struct ProductionHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = "plan"

    private var tabs: [ModuleTabItem] {
        var result: [ModuleTabItem] = []
        if auth.can("plan_list") { result.append(.init(id: "plan", title: "生产计划", icon: "calendar", color: .blue)) }
        if auth.can("plan_list") { result.append(.init(id: "progress", title: "项目进度", icon: "chart.bar", color: .teal)) }
        if auth.can("task_list") { result.append(.init(id: "task", title: "派任务单", icon: "paperplane", color: .orange)) }
        if auth.can("delivery_list") { result.append(.init(id: "delivery", title: "发货管理", icon: "shippingbox", color: .green)) }
        if auth.can("projectnameplate_list") { result.append(.init(id: "shippingDocs", title: "发货资料", icon: "doc.text", color: .teal)) }
        return result
    }

    var body: some View {
        NavigationView {
            VStack(spacing: 0) {
                if !tabs.isEmpty {
                    ModuleTabBar(items: tabs, selection: $selection)
                    Group {
                        switch selection {
                        case "progress": ProjectProgressView()
                        case "task": TaskListView()
                        case "delivery": DeliveryListView()
                        case "shippingDocs": AdminListView(module: .shippingDocs)
                        default: PlanListView()
                        }
                    }
                } else {
                    Text("当前账号没有生产交付模块的权限。")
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
            .background(PageBackground().ignoresSafeArea())
            .navigationTitle("生产交付")
            .toolbar {
                ToolbarItem(placement: .navigationBarLeading) {
                    AnnouncementBell()
                }
            }
        }
        .navigationViewStyle(.stack)
    }
}

private struct ProductionModuleRow: View {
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
