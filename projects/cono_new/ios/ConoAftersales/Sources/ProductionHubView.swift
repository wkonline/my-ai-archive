import SwiftUI

struct ProductionHubView: View {
    @EnvironmentObject private var auth: AuthStore

    var body: some View {
        NavigationView {
            List {
                Section("生产交付") {
                    if auth.can("plan_list") {
                        NavigationLink {
                            PlanListView()
                        } label: {
                            ProductionModuleRow(
                                icon: "calendar",
                                color: .blue,
                                title: "生产计划",
                                subtitle: "计划数量、交期、生产状态"
                            )
                        }
                    }

                    if auth.can("task_list") {
                        NavigationLink {
                            TaskListView()
                        } label: {
                            ProductionModuleRow(
                                icon: "paperplane",
                                color: .orange,
                                title: "派任务单",
                                subtitle: "按项目派单、负责人、下单数量"
                            )
                        }
                    }

                    if auth.can("delivery_list") {
                        NavigationLink {
                            DeliveryListView()
                        } label: {
                            ProductionModuleRow(
                                icon: "shippingbox",
                                color: .green,
                                title: "发货信息",
                                subtitle: "登记发货、收货信息、发货流水"
                            )
                        }
                    }
                }

                if !auth.can("plan_list") && !auth.can("task_list") && !auth.can("delivery_list") {
                    Text("当前账号没有生产交付模块的权限。")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("生产交付")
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
