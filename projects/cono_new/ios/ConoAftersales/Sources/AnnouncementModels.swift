import Foundation

struct AnnouncementAttachment: Decodable, Identifiable {
    let id: Int
    let token: String
    let name: String
    let size: Int
    let ext: String?
    let downloadUrl: String
    let downloadCount: Int?

    var displayName: String {
        name.isEmpty ? "附件" : name
    }

    var sizeText: String {
        let formatter = ByteCountFormatter()
        formatter.countStyle = .file
        return formatter.string(fromByteCount: Int64(size))
    }
}

struct Announcement: Decodable, Identifiable {
    let id: Int
    let title: String
    let content: String?
    let kind: Int
    let kindDisplay: String?
    let isTop: Bool
    let isActive: Bool?
    let publisherName: String?
    let publishTime: String?
    var isRead: Bool
    let attachments: [AnnouncementAttachment]

    var kindText: String {
        kindDisplay ?? (kind == 2 ? "通知" : "公告")
    }

    var shortTime: String {
        guard let raw = publishTime, !raw.isEmpty else { return "" }
        let normalized = raw.replacingOccurrences(of: "T", with: " ")
        return String(normalized.prefix(16))
    }
}

struct AnnouncementUnreadResponse: Decodable {
    let unread: Int
}
