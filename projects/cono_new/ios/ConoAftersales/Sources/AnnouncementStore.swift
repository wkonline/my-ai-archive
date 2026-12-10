import Foundation

@MainActor
final class AnnouncementStore: ObservableObject {
    static let shared = AnnouncementStore()

    @Published private(set) var unread = 0
    @Published private(set) var items: [Announcement] = []
    @Published private(set) var loading = false
    @Published private(set) var errorMessage: String?

    private var pollTask: Task<Void, Never>?

    private init() {}

    /// 三个 Tab 的铃铛共享同一个轮询任务，重复调用不会叠加。
    func startPolling() {
        guard pollTask == nil else { return }
        pollTask = Task { [weak self] in
            while !Task.isCancelled {
                await self?.refreshUnread()
                try? await Task.sleep(nanoseconds: 60 * 1_000_000_000)
            }
        }
    }

    func stopPolling() {
        pollTask?.cancel()
        pollTask = nil
    }

    func reset() {
        stopPolling()
        unread = 0
        items = []
        errorMessage = nil
        loading = false
    }

    func refreshUnread() async {
        do {
            unread = try await APIClient.shared.announcementUnreadCount()
        } catch {
            // 未读数只是提示，拉取失败不打扰用户
        }
    }

    func loadList() async {
        loading = true
        defer { loading = false }
        do {
            items = try await APIClient.shared.announcements()
            errorMessage = nil
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func markRead(_ item: Announcement) async {
        guard !item.isRead else { return }
        do {
            unread = try await APIClient.shared.markAnnouncementRead(id: item.id)
            if let index = items.firstIndex(where: { $0.id == item.id }) {
                items[index].isRead = true
            }
        } catch {
            // 标记失败不影响阅读，下次进入详情会再试
        }
    }

    func markAllRead() async {
        do {
            unread = try await APIClient.shared.markAllAnnouncementsRead()
            for index in items.indices {
                items[index].isRead = true
            }
        } catch {
            errorMessage = error.localizedDescription
        }
    }
}
