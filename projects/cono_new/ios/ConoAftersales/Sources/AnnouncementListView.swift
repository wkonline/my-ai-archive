import SwiftUI

struct AnnouncementListView: View {
    @ObservedObject private var store = AnnouncementStore.shared
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationView {
            Group {
                if store.loading && store.items.isEmpty {
                    ProgressView("加载中…")
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else if store.items.isEmpty {
                    VStack(spacing: 10) {
                        Image(systemName: "bell.slash")
                            .font(.largeTitle)
                            .foregroundColor(.secondary)
                        Text(store.errorMessage ?? "暂无公告")
                            .font(.subheadline)
                            .foregroundColor(.secondary)
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                } else {
                    List(store.items) { item in
                        NavigationLink(destination: AnnouncementDetailView(announcement: item)) {
                            AnnouncementRow(item: item)
                        }
                        .listRowBackground(item.isRead ? Color.clear : AppTheme.accent.opacity(0.06))
                    }
                    .listStyle(.plain)
                    .refreshable {
                        await store.loadList()
                        await store.refreshUnread()
                    }
                }
            }
            .navigationTitle("公告通知")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .navigationBarLeading) {
                    Button("关闭") { dismiss() }
                }
                ToolbarItem(placement: .navigationBarTrailing) {
                    Button("全部已读") {
                        Task { await store.markAllRead() }
                    }
                    .disabled(store.unread == 0)
                }
            }
            .task {
                await store.loadList()
                await store.refreshUnread()
            }
        }
        .navigationViewStyle(.stack)
    }
}

private struct AnnouncementRow: View {
    let item: Announcement

    var body: some View {
        HStack(alignment: .top, spacing: 10) {
            Circle()
                .fill(item.isRead ? Color.clear : Color.red)
                .frame(width: 8, height: 8)
                .padding(.top, 6)

            VStack(alignment: .leading, spacing: 5) {
                HStack(spacing: 5) {
                    if item.isTop {
                        Text("置顶")
                            .font(.caption2)
                            .padding(.horizontal, 5)
                            .padding(.vertical, 1)
                            .background(Color.red.opacity(0.12))
                            .foregroundColor(.red)
                            .cornerRadius(4)
                    }
                    Text(item.title)
                        .font(.subheadline.weight(item.isRead ? .regular : .semibold))
                        .lineLimit(2)
                }

                HStack(spacing: 5) {
                    Text(item.kindText)
                    Text("·")
                    Text(item.publisherName ?? "")
                    Text("·")
                    Text(item.shortTime)
                    if !item.attachments.isEmpty {
                        Image(systemName: "paperclip")
                        Text("\(item.attachments.count)")
                    }
                }
                .font(.caption2)
                .foregroundColor(.secondary)
            }

            Spacer(minLength: 0)
        }
        .padding(.vertical, 4)
    }
}
