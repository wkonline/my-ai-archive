import SwiftUI

struct MainTabView: View {
    @EnvironmentObject private var auth: AuthStore

    var body: some View {
        TabView {
            if auth.can("service_list") {
                ServiceListView()
                    .tabItem {
                        Label("售后", systemImage: "wrench.and.screwdriver")
                    }
            }

            if auth.can("plan_list") || auth.can("task_list") || auth.can("delivery_list") {
                ProductionHubView()
                    .tabItem {
                        Label("生产", systemImage: "hammer")
                    }
            }

            if auth.can("servicedetail_list") {
                ServiceDetailListView()
                    .tabItem {
                        Label("维修", systemImage: "square.and.pencil")
                    }
            }

            if auth.can("return_product_list") {
                ReturnProductListView()
                    .tabItem {
                        Label("返件", systemImage: "shippingbox")
                    }
            }

            ProfileView()
                .tabItem {
                    Label("我的", systemImage: "person.crop.circle")
                }
        }
        .accentColor(.blue)
    }
}
