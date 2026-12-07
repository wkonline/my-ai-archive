import SwiftUI

struct MainTabView: View {
    var body: some View {
        TabView {
            BusinessHubView()
                .tabItem {
                    Label("业务", systemImage: "briefcase")
                }

            ProductionHubView()
                .tabItem {
                    Label("生产", systemImage: "hammer")
                }

            ServiceHubView()
                .tabItem {
                    Label("售后", systemImage: "wrench.and.screwdriver")
                }

            StatisticsView()
                .tabItem {
                    Label("统计", systemImage: "chart.pie")
                }

            ProfileView()
                .tabItem {
                    Label("我的", systemImage: "person.crop.circle")
                }
        }
        .tint(AppTheme.accent)
    }
}
