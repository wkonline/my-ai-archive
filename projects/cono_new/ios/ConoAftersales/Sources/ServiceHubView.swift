import SwiftUI

struct ServiceHubView: View {
    @EnvironmentObject private var auth: AuthStore

    var body: some View {
        NavigationView {
            List {
                Section("售后管理") {
                    if auth.can("service_list") {
                        NavigationLink {
                            ServiceListView()
                        } label: {
                            BusinessModuleRow(
                                icon: "wrench.and.screwdriver",
                                color: .blue,
                                title: "售后服务",
                                subtitle: "售后开单、维修状态与返件状态"
                            )
                        }
                    }

                    if auth.can("servicedetail_list") {
                        NavigationLink {
                            ServiceDetailListView()
                        } label: {
                            BusinessModuleRow(
                                icon: "square.and.pencil",
                                color: .orange,
                                title: "维修记录",
                                subtitle: "故障现象、维修方法与维修人"
                            )
                        }
                    }

                    if auth.can("return_product_list") {
                        NavigationLink {
                            ReturnProductListView()
                        } label: {
                            BusinessModuleRow(
                                icon: "shippingbox",
                                color: .green,
                                title: "售后返件",
                                subtitle: "返件登记、发货人与返件日期"
                            )
                        }
                    }
                }

                if !auth.can("service_list") && !auth.can("servicedetail_list") && !auth.can("return_product_list") {
                    Text("当前账号没有售后模块的权限。")
                        .font(.subheadline)
                        .foregroundColor(.secondary)
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("售后")
        }
        .navigationViewStyle(.stack)
    }
}
