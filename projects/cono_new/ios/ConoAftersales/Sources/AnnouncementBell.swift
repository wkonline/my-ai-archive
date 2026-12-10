import SwiftUI

struct AnnouncementBell: View {
    @ObservedObject private var store = AnnouncementStore.shared
    @State private var showList = false

    var body: some View {
        Button {
            showList = true
        } label: {
            ZStack(alignment: .topTrailing) {
                Image(systemName: "bell")
                    .font(.system(size: 17, weight: .medium))
                    .foregroundColor(AppTheme.accent)
                    .padding(6)

                if store.unread > 0 {
                    Circle()
                        .fill(Color.red)
                        .frame(width: 9, height: 9)
                        .overlay(Circle().stroke(Color(.systemBackground), lineWidth: 1.5))
                        .offset(x: 3, y: -2)
                }
            }
        }
        .accessibilityLabel(store.unread > 0 ? "公告通知，\(store.unread) 条未读" : "公告通知")
        .sheet(isPresented: $showList) {
            AnnouncementListView()
        }
        .onAppear { store.startPolling() }
    }
}
