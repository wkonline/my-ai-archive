import SwiftUI

struct ServiceHubView: View {
    @EnvironmentObject private var auth: AuthStore
    @State private var selection = "service"

    private var tabs: [ModuleTabItem] {
        var result: [ModuleTabItem] = []
        if auth.can("service_list") { result.append(.init(id: "service", title: "售后服务", icon: "wrench.and.screwdriver", color: .blue)) }
        if auth.can("servicedetail_list") { result.append(.init(id: "detail", title: "维修记录", icon: "square.and.pencil", color: .orange)) }
        if auth.can("return_product_list") { result.append(.init(id: "return", title: "售后返件", icon: "shippingbox", color: .green)) }
        if auth.can("flow_archive_list") { result.append(.init(id: "archive", title: "产品档案", icon: "cube.box", color: .purple)) }
        if auth.can("flow_out_list") { result.append(.init(id: "out", title: "寄出登记", icon: "paperplane", color: .teal)) }
        if auth.can("flow_return_list") { result.append(.init(id: "flowReturn", title: "返回登记", icon: "arrow.uturn.backward", color: .indigo)) }
        return result
    }

    var body: some View {
        NavigationView {
            VStack(spacing: 0) {
                GradientPageHeader(
                    title: "售后",
                    subtitle: tabs.first(where: { $0.id == selection })?.title ?? "售后单据",
                    icon: "wrench.and.screwdriver.fill",
                    badges: tabs.map(\.icon)
                )
                .padding(.horizontal, 16)
                .padding(.top, 8)
                .padding(.bottom, 4)
                if !tabs.isEmpty {
                    ModuleTabBar(items: tabs, selection: $selection)
                    Group {
                        switch selection {
                        case "detail": ServiceDetailListView()
                        case "return": ReturnProductListView()
                        case "archive": FlowArchiveListView()
                        case "out": FlowOutListView()
                        case "flowReturn": FlowReturnListView()
                        default: ServiceListView()
                        }
                    }
                } else {
                    Text("当前账号没有售后模块的权限。")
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
            .navigationTitle("售后")
        }
        .navigationViewStyle(.stack)
    }
}
